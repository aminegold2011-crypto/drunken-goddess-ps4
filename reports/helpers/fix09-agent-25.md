# fix09 — helper report agent-25 (fresh-RDP regeneration, logo A/V parity, owner-branch cross-audit)

## Summary

Independent helper work for `fix09` (movie manifest staleness, duplicate `/app0` movie layout, boot-logo movie parity — P01-A/B/E + par07), reviewed against owner branch `origin/agent-1/fix09` at commit `28aa3efddec47b59c20b23cf1b5eea4e3e058ede` and against the original extracted game media (`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK`, 85 original movies / 484,012,981 B).

Confirmed on this fresh RDP (agent-25, Python 3.12.10, ffmpeg/ffprobe 9.1 essentials):

- The owner's new `prepare_movies.py` serializer reproduces the canonical uniform720 manifest `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f` (292,017 B, pure CRLF, indent=2 `ensure_ascii=True`) **byte-for-byte** when `generated_utc` and `summary.wall_seconds` are pinned (I passed `--generated-utc 2026-12-31T23:57:58Z` and set `wall_seconds` to canonical `14.341`; all 85 payload digests match, pack digest `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`).
- A raw owner-script run without a `wall_seconds` override differs from canonical only in `summary.wall_seconds` (204.624 measured vs 14.341 embedded) and is 292,018 B / sha `64dbe61a...`; payloads are 85/85 identical in both the main and owner regenerations.
- Owner `build_movie_pack.py --verify-only` passes 85/85 checks (probe/faststart/ctts/frames/fps/duration/audio/meta/decode, errors=0, `wrote=False`) against regenerated payloads; Python `test_build_movie_pack.py` 15/15 OK including `RealPayloadsTest`; `test_build_game_bundle.py` 8/8 OK.
- Decoded boot-logo A/V parity (movie_68/69/70 vs original `T_PRERENDER_OP_EN/JP/SC.mp4`) passes: SSIM All 0.981910 / 0.982004 / 0.984310 over 973 frames, PSNR avg 41.55 / 41.53 / 41.79 dB (min 34.41 dB, 0 frames < 30 dB), zero decode errors both sides, audio PCM correlation 0.995112 at lag 0 samples (SNR 20.11 dB).

**Verdict: NOT READY to merge / not fix09-complete as of `28aa3efd`.** Blocking findings reproduced by the helper:

1. C++ tests on the owner branch fail: `dg_runtime_tests` exit 1, checks=6694, **73 failures** (64 FAIL checks + 9 FATAL mutation fixtures); `dg_fam_integration_tests` exit 1, **1 of 16 tests failed** (4 checks). The owner changed the committed manifest/fragment but did not update `tests/runtime/runtime_tests.cpp` or `tests/test_fam_integration.cpp`.
2. **39 stale pin references** remain in active tests/docs/bundle metadata (`runtime_tests.cpp` 11, `movie_preparation.md` 13, `RELEASE_GAPS.md` 5, `video_runtime.md` 3, `bundle_lock.json`/`budget_report.*`/`bundle_report.json`/`release_gaps.json` 7), including bundle lock x10 fragment `7feb5f94...` (60,170 B) vs current `b6801f6b...` (58,168 B).
3. Remaining fix09 scope is absent from this commit: no `src/` changes (boot-logo decode/playback parity P01-E and the confirmed `GetLocalizedLogoMovie` rule mismatch from agent-22), no `scripts/ps4/` changes (single `/app0/movies` staging, no duplicate `assets/video` loose copies, manifest staging), and `src/runtime/app_assets.cpp:126` still sets `validate_loose_on_mount = true` (agent-22 H3 mount hazard).

Evidence bundle: `reports/evidence/fix09/agent25/` (`verify_owner_fix09.py`, `owner_branch_audit.json`, `manifest_regen_audit.json`, `logo_av_parity.py`, `logo_av_parity_result.json`, `cpp_test_failures.json`).

## Findings

### 1. Original extraction and fresh regeneration

- Original cache populated with `python bin\ps4-fetch.py ensure`; extracted all 85 movies from `PUKEY_GODDESS_SHOT_TRICK-Windows.pak` into `C:\dgps4-cache\analysis\video` (484,012,981 B). Re-run extraction manifest `work\fix09\extracted_manifest_rerun.json` differs from committed `analysis/video/extracted_manifest.json` only in `/generated_utc`; all video entries/hashes identical.
- Original logos verified directly: EN `T_PRERENDER_OP_EN.mp4` 83,715,183 B `3fa30081...`, JP 83,685,215 B `d71372d4...`, SC 53,918,832 B `a9d4badb...` (all 1920x1080 High@L4.2, 973 frames, 40.541667 s, AAC-LC 48 kHz stereo).
- **Main baseline** `repo\tools\ps4\prepare_movies.py --policy uniform720` produced 85/85 outputs byte-identical to canonical payloads (118,386,369 B, pack_digest `a670e088...`, 85/85 1280x720 High@L4.0 transcode) but a stale-contract manifest: 180,475 B sha `0fa37f3f...`, compact LF, `summary.escalated=19`, host `output.out_dir`, missing `recipe.uniform720_escalated_contract` and `recipe.regenerated_from`. The owner validator rejects it with exactly 4 errors (POSIX out_dir, escalated!=0, two missing recipe keys).
- **Owner script** (`28aa3efd`) fresh run: 85/85 outputs match canonical; manifest 292,018 B sha `64dbe61a93c16612449c4df584b9d657f46eb0d203d043c3c0152af89b7943a1`; single diff field vs canonical = `summary.wall_seconds` (204.624 vs 14.341). Pinning `wall_seconds` to 14.341 and re-serializing through the owner's `serialize_manifest_bytes()` yields the exact 292,017 B / `370f53cf...` canonical bytes.
- Provenance caveat: canonical `370f53cf...` was produced by the p93 evidence generator (`agent-12/help-p93:reports/evidence/p93/agent12/gen_uniform720_manifest.py`, blob `4d71da456eb3667a398428ec7433976c2170c8fa`), which writes pretty JSON in Windows text mode (CRLF) and embeds `generated_utc` + generator `wall_seconds=14.341`. The owner added `--generated-utc` but no wall-seconds pin; deterministic byte reproduction of the committed manifest from `prepare_movies.py` requires either a `--wall-seconds` override or documenting that `wall_seconds` is provenance metadata (not a content hash input). Payloads and content hashes are deterministic (85/85 in both regenerations).

### 2. C++ test failures reproduced on owner branch

Built owner snapshot with CMake + Ninja + MinGW g++ 14.2.0 (Release, tests ON) and ran binaries:

- `dg_runtime_tests.exe`: exit 1, `checks=6694`, `failures=73` (`foundation_failures=73`, other categories 0). Breakdown: 64 `FAIL` checks + 9 `FATAL` mutation fixtures.
  - `tests/runtime/runtime_tests.cpp` still pins the old action-policy manifest: size `165744`, sha `1df0c144...`, copy=18/remux_faststart=1/transcode=66, resolutions 1280x720=66 / 1320x600=1 / 1920x1080=18, totalOutputBytes `376766973`, pack digest `0ad3fad8...` (lines 77-120, 138-146, 178-181, 218-225, 312, 356, 1049-1052).
  - `testManifestMutations` (lines 266+) does compact-string `replaceFirstOrDie` on the now pretty-printed CRLF manifest; all 9 fixtures fail with `FATAL: mutation fixture '<name>' could not find pattern: ...` (`"schema":"dgps4.prepared-movies.v1"`, `"payload_committed":false`, `"pack_digest_sha256":"0ad3fad8`, `"output_relpath":"movies/movie_00.mp4"`, `"fps":"24/1"`, `"action":"transcode"`, `"no_ctts":null,`, `"top_level_boxes":[...]`, digest-disabled variant), turning every negative mutation check into FAIL.
- `dg_fam_integration_tests.exe`: exit 1, 16 tests, 1 failed (`fam_integration.catalog_loads_and_joins_compiled_manifests`) with 4 checks at `tests/test_fam_integration.cpp:384/390/391/406`: index 51 `T_FAM_RULE_CUTIN` is now `transcode`/1280x720 (canonical), test expects `remux_faststart`/1920x1080 for rule and movie join.

### 3. Stale pins remaining on owner branch (39 hits in active files)

| File | Hits | Key stale values |
|---|---|---|
| `tests/runtime/runtime_tests.cpp` | 11 | `165744`, `1df0c144`, `376766973`, `0ad3fad8` |
| `docs/ps4/movie_preparation.md` | 13 | `0ad3fad8`, `1df0c144`, `165744`, `376766973` |
| `docs/RELEASE_GAPS.md` | 5 | `326d39c7`, `7feb5f94`, `58122` |
| `docs/architecture/video_runtime.md` | 3 | `165744`, `1df0c144`, `0ad3fad8` |
| `analysis/bundle/bundle_lock.json` | 1 | x10 fragment sha `7feb5f94...` (60,170 B) vs actual `b6801f6b...` (58,168 B) |
| `analysis/bundle/budget_report.json` / `.md` | 2 | `7feb5f94` |
| `analysis/bundle/bundle_report.json` | 1 | `7feb5f94` |
| `analysis/release_gaps.json` | 3 | `376766973` raw_video_bytes; drift note claiming current fragment `326d39c7` |

Note: `test_build_game_bundle.py` (8/8) and `test_build_movie_pack.py` (15/15) pass despite the stale lock/report values because they only compare the x10 lock path field, not its digest; the bundle lock/budget reports still misdescribe the shipped fragment and must be regenerated or updated with the new owner commit.

### 4. Decoded boot-logo A/V parity vs original

Method: `reports/evidence/fix09/agent25/logo_av_parity.py` — decode both original extracted MP4 and port payload with pinned ffmpeg 9.1; video SSIM/PSNR after exact section-5.1 uniform scale+pad to 1280x720 (`scale=1280:720:force_original_aspect_ratio=decrease:force_divisible_by=2,pad=1280:720:...`), per-frame scan for <30 dB frames and decode-error lines; audio decoded to 48 kHz stereo s16le, FFT cross-correlation for best lag, correlation and SNR.

| Logo | Port payload | SSIM All (973 fr) | PSNR avg / min | Frames <30 dB | Decode err orig/port | Audio corr (lag) / SNR |
|---|---|---|---|---|---|---|
| EN (movie_68) | 20,567,661 B `6badd1ba...` | 0.981910 | 41.547 / 34.418 dB | 0 | 0 / 0 | 0.995112 (lag 0) / 20.11 dB |
| JP (movie_69) | 20,693,764 B `a72717ad...` | 0.982004 | 41.531 / 34.410 dB | 0 | 0 / 0 | 0.995112 (lag 0) / 20.11 dB |
| SC (movie_70) | 20,171,956 B `bf404489...` | 0.984310 | 41.793 / 34.437 dB | 0 | 0 / 0 | 0.995112 (lag 0) / 20.11 dB |

Audio PCM: originals identical across all three (7,784,000 B, sha `4a828b2f...`); port outputs identical (7,784,000 B, sha `47bc16eb...`) — expected AAC re-encode, no sample-length drift, zero-sample lag, max abs diff 14,668 / RMS diff 1,327 on 16-bit scale. Limitations: this proves decoded-stream alignment against original media, not PS4 hardware decoder/renderer output; console run remains PENDING.

### 5. Scope gaps for fix09 (still open after `28aa3efd`)

- Owner commit diff = 8 files: `.gitattributes`, `analysis/release_gaps.json`, prepared manifest, two video fragments, `tests/assets/test_build_movie_pack.py`, `tools/ps4/build_movie_pack.py`, `tools/ps4/prepare_movies.py`. Zero `src/`, zero `scripts/ps4/`, zero `.github/` changes.
- `scripts/ps4/package_full.py` still stages bundle loose entries as `assets/video/movie_XX.mp4` (duplicate of `/app0/movies`), lacks `--extra-file-list`, and never stages `prepared_movies_manifest.json`; canonical PKG layout is 85 `movies/*.mp4` + manifest, not a duplicate loose tree.
- `src/runtime/app_assets.cpp:126` still sets `options.validate_loose_on_mount = true`, so removing `/app0/assets/video/movie_XX.mp4` loose files can make `AssetRegistry::mount` fail (agent-22 H3).
- Boot-logo P01-E parity: no decoder/playback code or tests added. Agent-22's confirmed original-exe rule (`BCS_BootNoticeWidget::GetLocalizedLogoMovie @ 0x144e488c0`: `StartsWith(ci) "ja"` -> JP, `"zh-Hans"` -> SC, `_wcsicmp "zh-CN"/"zh-SG"` -> SC, else EN, null fallback EN) still differs from port `src/gameplay/boot_sequence.cpp:132` exact `ja`/`zh-Hans` matching; not fixed here.

## Changes

- Added helper evidence under `reports/evidence/fix09/agent25/`:
  - `verify_owner_fix09.py` — rerunnable cross-artifact verifier (manifest bytes/contract, fragment consistency + `/app0/movies` mapping, `.gitattributes` pin, stale pin scan, scope gaps, optional parity summary).
  - `owner_branch_audit.json` — verifier output on `origin/agent-1/fix09` @ `28aa3efd` (`verdict: FAIL`, 7 blocking findings, 39 stale hits, scope gap details, parity rollup).
  - `manifest_regen_audit.json` — tool hashes, original extraction hashes, main vs owner regeneration comparison, canonical provenance note, logo PCM hashes, test outcomes.
  - `logo_av_parity.py` + `logo_av_parity_result.json` — decoded A/V parity script and full per-logo results.
  - `cpp_test_failures.json` — all 64 FAIL lines, 9 FATAL fixture lines, fam-integration failures and summary counters.
- Added this helper report.
- No production code, owner files, pinned data, or tests were modified on this helper branch/report; no original game binaries/media committed.

## Verification

- `python bin\ps4-fetch.py ensure` — original files populated (107 files); extracted 85 videos / 484,012,981 B; SHA-256 checks on all 85 outputs vs canonical payloads = 85/85 identical for both main and owner regeneration.
- Owner regeneration command: `python work\fix09\owner_prepare_movies.py --policy uniform720 --source-manifest repo\analysis\video\extracted_manifest.json --source-dir C:\dgps4-cache\analysis\video --out-dir C:/dgps4-cache/analysis/video_prepared_720 --output-manifest work\fix09\owner_regen_manifest.json --generated-utc 2026-12-31T23:57:58Z --ffmpeg ... --ffprobe ... --jobs 4` → `summary: inputs=85 outputs=85 passed=85 failed=0 actions={'transcode': 85} escalated=0`, `verify: probe=85 faststart=85 decode=85 frames=85 fps=85 duration=85 audio=85 no_ctts=85`, `pack_digest=a670e088...`, wall 204.62 s; manifest 292,018 B sha `64dbe61a...`; after `wall_seconds=14.341` pin → 292,017 B `370f53cf...` exact match (`pinned_wall_seconds_matches_canonical_bytes: true`).
- Owner `tools\ps4\build_movie_pack.py --verify-only --policy uniform720 ...` (in owner checkout, payloads at `C:/dgps4-cache/analysis/video_prepared_720`) → `verify: outputs=85 ... decode=85 errors=0`, `actions={'transcode': 85}`, manifest `370f53cf`, fragment `b6801f6b...` 58,168 B, `wrote=False mode=verify-only`, exit 0.
- `python tests\assets\test_build_movie_pack.py` → `Ran 15 tests in 1.468s OK` (includes RealPayloadsTest with real cache payloads; 13+1 skipped is only without payloads). `python tests\assets\test_build_game_bundle.py` → `Ran 8 tests in 84.952s OK`.
- CMake/Ninja build of owner ref (`dg_runtime_tests`, `dg_fam_integration_tests`) succeeded; execution results: `dg_runtime_tests.exe` exit 1 (`checks=6694 failures=73 foundation_failures=73`), `dg_fam_integration_tests.exe` exit 1 (`16 test(s) run, 1 failed`; failure lines recorded).
- `python reports\evidence\fix09\agent25\verify_owner_fix09.py --repo <owner checkout> --base-ref origin/main --parity-json work\fix09\logo_av_parity.json --json-out ...` → exit 1, `verdict: FAIL`; manifest canonical bytes match true, reserializes byte-exact true, fragments match manifest 85/85, `.gitattributes` pin line present; 7 blocking findings + 39 stale hits.
- `python work\fix09\logo_av_parity.py --threads 2 --out work\fix09\logo_av_parity.json --port-dir work\fix09\prep_main\movies` → `all_ok=True`, metrics table above.

## Handoff / Next steps

1. **Owner agent-1 (blocking):** update `tests/runtime/runtime_tests.cpp` to canonical manifest (`370f53cf...`, 292,017 B, 85/85 transcode, 1280x720, output 118,386,369 B, pack digest `a670e088...`, `escalated=0`, two new recipe keys) and make `testManifestMutations` operate on the pretty CRLF manifest (search pretty tokens or mutate parsed JSON + re-serialize). Update `tests/test_fam_integration.cpp:384-406` for `T_FAM_RULE_CUTIN` index 51 = transcode/1280x720; rebuild and re-run both C++ binaries to 0 failures.
2. **Owner agent-1:** refresh or regenerate stale active docs/bundle metadata (`docs/RELEASE_GAPS.md`, `docs/architecture/video_runtime.md`, `docs/ps4/movie_preparation.md`, `analysis/bundle/bundle_lock.json` x10 fragment digest/size, `budget_report.*`, `bundle_report.json`, x10 fragment hash in `analysis/release_gaps.json` drift note), or explicitly mark them as pre-canonical history if not live pins. Re-run `test_build_game_bundle.py`/`test_build_movie_pack.py`.
3. **Remaining fix09 scope (P01-A/B/E + par07):** single canonical `/app0/movies` staging without duplicate `assets/video` loose copies; `package_full.py`/CI support for staging `prepared_movies_manifest.json` (and clean manifest copies); resolve `validate_loose_on_mount` hazard (`src/runtime/app_assets.cpp:126` / AssetRegistry mount) per agent-22 H3; apply agent-22's confirmed `GetLocalizedLogoMovie` culture rule + tests in `src/gameplay/boot_sequence.cpp`/`tests/test_boot_sequence.cpp`/`data/config/boot_config.json` and boot-logo decode parity tests.
4. **Determinism:** add `--wall-seconds` (or documented provenance pin) to `prepare_movies.py` if regenerated manifest bytes must equal `370f53cf...` without post-editing; otherwise state in `docs/ps4/movie_preparation.md` that canonical wall time/utc are pinned evidence provenance while payload digests are reproducible (85/85 verified on a fresh RDP).
5. **Console:** PS4 hardware playback/crash verification of final PKG remains PENDING (no console available to this agent); host-side media parity is verified here only.
