# fix09 — Movie manifest staleness, duplicate /app0 movie layout and boot logo movie parity (P01-A/B/E + par07)

## Summary

Owner: agent-1, branch `agent-1/fix09` (built on `28aa3efd`, plus the layout/boot-logo/test/docs commit delivered with this report), 2027-01-01.

All three confirmed original-vs-port mismatches from the fix09 brief are fixed on the host and covered by automated tests:

1. **Stale prepared-movies manifest** — `analysis/video/prepared_movies_manifest.json` is now the canonical `uniform720` manifest `370f53cf…` (292,017 B, 85/85 `transcode`, output 118,386,369 B, `summary.escalated=0`, pack digest `a670e088…`) instead of the stale `action` manifest `1df0c144…` (165,744 B, 18 copy / 1 remux_faststart / 66 transcode, 376,766,973 B). Both video fragments were regenerated to match (`b6801f6b…`, 58,168 B).
2. **Duplicate `/app0` movie layout** — `scripts/ps4/package_full.py` stages one `/app0/movies/` layout: bundle loose `video/movie_XX.mp4` becomes `movies/movie_XX.mp4` and the canonical manifest is validated against the staged payloads and staged once at `movies/prepared_movies_manifest.json`. No `assets/video/` duplicate copy is produced. Runtime mounts keep pack SHA-256 verification and validate the (never AssetRegistry-loaded) loose movie entries lazily (`validate_loose_on_mount=false`); VideoService/boot flow read `/app0/movies/…`.
3. **Boot logo movie parity** — the port now implements the original `BCS_BootNoticeWidget::GetLocalizedLogoMovie` rule (case-insensitive prefix `ja` → JP, `zh-Hans` → SC, exact `zh-CN`/`zh-SG` → SC, else EN), the config compiler/data were regenerated, and the boot slice cross-checks the localized logo record against `analysis/video/prepared_movies_manifest.json` (`prepared_verified`, output relpath/app0 path/bytes/SHA-256/1280x720 metadata). Timing stays 973 frames / 40.541667 s metadata, play tick 48 → finish tick 2481 (40.55 s @ 60 Hz, +0.5 tick).

PS4 console verification (decode, playback, first frame, crash proof) remains **PENDING** — no console hardware was used. Host tests, packaging evidence on the 85 canonical payloads, and independent helper verifications are green; residuals are listed in Handoff / Next steps.

## Findings

### Prepared-movie manifest and original payloads

- Stale in-tree manifest (main/5ad3c14a before fix09): 165,744 B, SHA-256 `1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab`, policy `action`, 18 `copy` + 1 `remux_faststart` + 66 `transcode`, 376,766,973 B, pack digest `0ad3fad8a731d331870ed1767a65951b3fc2c88a9c6440ac1854c9df4f1b918d`. Its 19 copy/remux entries claimed original 1080p sources while the shipped p93 payloads were uniform 1280x720 transcodes.
- Canonical shipped manifest (p93/p95 final, now committed): 292,017 B, SHA-256 `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`, 2-space pretty JSON + CRLF, `.gitattributes` `-text` so git does not LF-normalize it; `policy=uniform720`, 85/85 `transcode`, 85x `1280x720` `High@L4.0`, output 118,386,369 B, input 484,012,981 B, `summary.escalated=0`, pack digest `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`, generated_utc `2026-12-31T23:57:58Z`, wall_seconds `14.341`, out_dir `C:/dgps4-cache/analysis/video_prepared_720`.
- Fresh extraction from the original pak (`tools/video/extract_videos.py`): 85 movies, 484,012,981 B, duration 354.183 s; resolutions `1320x600`:1, `1920x1080`:18, `2560x1440`:66; profiles `High@L4.2`:17, `Main@L3.1`:1, `Main@L4.2`:1, `Main@L5.0`:66; fps `24/1`:75, `30/1`:10; audio `aac LC 48000Hz 2ch`:84, none:1; `missing_referenced=0`, `extracted_unreferenced=0`. The regenerated 401,626 B extracted manifest (`a33ca8dc…`) differs from committed `analysis/video/extracted_manifest.json` only in `generated_utc` (`2026-12-29T10:36:36Z` vs `2027-01-01T05:40:14Z`).
- Verified 85 canonical payloads from the cache (copied from agent-58, 118,386,369 B): every size/SHA-256/probe/faststart/ctts/frames/fps/duration/audio/meta/decode check passes (0 errors) and the recomputed pack digest is `a670e088…`.
- Host libx264 dependence (hypothesis: x264 CPU/SIMD path): independent fresh re-encodes gave 85/85 byte-identical payloads on an Intel Xeon 8573C (agent-25), 82/85 on AMD EPYC 9V74 (agent-54/agent-58; logos `movie_68/69/70` each +1 B with identical metadata) and 72/85 on EPYC 7763 (agent-48). Manifest bytes are reproducible when the payloads match and `--generated-utc 2026-12-31T23:57:58Z --wall-seconds 14.341` (plus pinned out_dir/ffmpeg/Python) are supplied; the serializer round-trip contract is pinned in `tests/assets/test_build_movie_pack.py`.

### Duplicate movie layout (M6) and runtime mount

- Canonical package staging (p95 tree 5ad3c14a, p93 final hotfix) had 423 files / 2,762,861,862 B: 96 assets = manifest `e74af7a2…` 1,131,680 B + 10 packs 2,444,803,422 B + 85 loose `assets/video/movie_XX.mp4` 118,386,369 B; plus 321 extras including 85 duplicate `movies/movie_XX.mp4` and three identical copies of the manifest.
- The canonical manifest requires `output_relpath=movies/movie_XX.mp4`, `app0_path=/app0/movies/movie_XX.mp4`, `output.app0_prefix=/app0/movies`; the bundle loose entries are `video/movie_XX.mp4`. Old `package_full.py` staged loose entries under `assets/<path>`, creating the duplicate layout and no prepared manifest in `/app0/movies/`.
- Bundle manifest `e74af7a2…` declares 85 loose `video/movie_XX.mp4` entries. `AssetRegistry::mount` defaults to `validate_loose_on_mount=true`, so removing `assets/video` without a runtime change would fail mount on PS4 (fatal in p95/p93 `ps4_entry` with `allow_missing_assets=false`). All 85 loose movie assets are on-demand and never read through AssetRegistry — VideoService and boot flow read `/app0/movies/movie_XX.mp4` directly — so pack SHA-256 is still verified at mount and loose validation is lazy (`validate_loose_on_mount=false` in both packaged-PS4 mount sites in main).
- Single-layout staging projection for the real bundle (agent-22 H3): drop 85 `assets/video` copies + 2 duplicate manifests → 336 files / 2,643,891,459 B (assets 11 / 2,445,935,102; extras 319 / 190,804,912; 118,970,403 B removed), bundle/reference unchanged (2,681 entries, 85 loose, 2,563,189,791 B).

### Boot logo movies vs original

- Original pak logos: EN 83,715,183 B `3fa30081…`, JP 83,685,215 B `d71372d4…`, SC 53,918,832 B `a9d4badb…`; all 1920x1080 `High@L4.2`, 24/1 fps, 973 frames, edited duration 40.541667 s (elst 3,648,750/90,000; raw mvhd/audio mdhd 40.576), AAC-LC 48 kHz stereo 1902 frames, faststart `ftyp/moov/uuid/free/mdat`; `data/config/boot_config.json` maps the three variants to `Movie/Logo/T_PRERENDER_OP_{EN,JP,SC}.mp4` and matches 3/3.
- Canonical 720p logo payloads (indices 68/69/70): EN 20,567,661 B `6badd1ba…`, JP 20,693,764 B `a72717ad…`, SC 20,171,956 B `bf404489…`; 1280x720 `High@L4.0`, 24/1 fps, 973 frames, 40.541667 s, AAC-LC 48 kHz stereo 1902 frames, faststart, no ctts.
- Decoded original-vs-prepared logo parity (agent-25, evidence `reports/evidence/fix09/agent25/`): SSIM 0.98191 / 0.98200 / 0.98431 (EN/JP/SC), PSNR avg 41.55 / 41.53 / 41.79 dB (min 34.41, 0 frames < 30 dB), decode errors 0/0, audio correlation 0.995112 at lag 0, SNR 20.11 dB.
- Original selection function `BCS_BootNoticeWidget::GetLocalizedLogoMovie` at VA `0x144e488c0` (file offset `0x4E47EC0`, corroborated independently by agent-22 via capstone and agent-58): calls `FCulture::GetName()`, then `StartsWith(ignore-case) "ja"` → `LogoMovieJP` (+0x348), `StartsWith(ignore-case) "zh-Hans"` → `LogoMovieSC` (+0x358), `_wcsicmp("zh-CN")`/`_wcsicmp("zh-SG")` → SC, else `LogoMovieEN` (+0x350); null JP/SC falls back to EN. UE property metadata: `LogoMovieJP` 0x14784c0c0 offset 0x348, `LogoMovieEN` 0x14784c100 offset 0x350, `LogoMovieSC` 0x14784c140 offset 0x358 (offset mapping verified by agent-22's `verify_original_logo_select.py`, 46 assertions OK).
- Port mismatch before fix09: `boot_sequence.cpp` matched only exact lower-case `ja` and `zh-Hans` (copied from `WB_Title_Logo.Update Image` texture switch, a different function), so `ja-JP`, `zh-hans-CN`, `zh-CN`, `zh-SG` fell back to EN; `compile_config_data.py` also mapped `zh-Hant` → SC while the original returns EN for `zh-Hant`.
- Boot-slice timing: logo starts play at tick 48 and `logo_finished` at tick 2481 → 40.55 s at 60 Hz vs 40.541667 s metadata (+0.008333 s = +0.5 tick; `ConvertedBootMediaPlayer::update` finishes on the first tick where `elapsed >= duration`). Boot slice previously read only `video_inventory.json` + `boot_config.json` and ignored the prepared manifest/MP4 bytes (`payload_present=false`); it now additionally validates the localized logo against the prepared manifest (schema, policy, contiguous index 0..84, index 68/69/70 input SHA-256 vs video_inventory, output relpath/app0 path/bytes/SHA-256/width/height, summary outputs/passed/escalated/pack digest). It still does not decode MP4 bytes — host runtime tests and real PS4 decode (fix05/fix10) own that.
- Budget: replacing canonical 720p logos with the original 1080p files adds 159,885,849 B, exceeding the uniform720 bundle budget headroom of 141,078,737 B by 18,807,112 B unless the duplicate loose `assets/video` copies (118,386,369 B) are removed. The canonical committed manifest and 2.5 GiB packaging pin the 720p logos; the 1080p→720p downscale is an intentional uniform720-policy residual, not a hidden mismatch.

### Stale tests, pins and docs

- On `28aa3efd` the updated manifest broke C++ tests still pinned to the old action manifest: `dg_runtime_tests` 73 failures / 6,694 checks (stale `1df0c144`/`165744`/`0ad3fad8`/18-1-66 pins plus 9 FATAL compact-JSON mutation fixtures) and `dg_fam_integration_tests` 1/16 failed (index 51 `T_FAM_RULE_CUTIN` now transcode 1280x720). Owned fixes in this branch make both green (results below).
- Legacy v1 reference metadata in `analysis/bundle/{bundle_lock,budget_report.json,budget_report.md,bundle_report.json}` still records the historical x10 fragment (60,170 B / `7feb5f94…`), x11 fragment (`b1655f48…`) and `resolution: overlay` for x01/x04/x05. Those files are derived from the full ~2.5 GiB payload bundle, which is not present on this host, so they were not hand-edited; the drift, current real hashes and `--allow-nonreference-bundle` requirement are documented in `docs/RELEASE_GAPS.md` (PKG-02), `analysis/release_gaps.json` and `docs/ps4/bundle_build.md`.
- `prepare_movies.py` defaults were still `--policy action` and `video_prepared` out-dir, and overwrote the committed manifest by default; `--generated-utc` alone could not reproduce `summary.wall_seconds`; `--verify-only` accepted `escalated=19`. `build_movie_pack.py --verify-only` rejected a companion `movies/prepared_movies_manifest.json` (breaking the single layout). All fixed and tested.

## Changes

- **Manifest and fragments** (`analysis/video/prepared_movies_manifest.json`, `analysis/video/video_fragment.json`, `analysis/video/video_fragment_uniform720.json`, `.gitattributes`): canonical uniform720 manifest `370f53cf…` 292,017 B pretty CRLF kept byte-exact with `-text`; both fragments 58,168 B `b6801f6b…` with single-layout notes (`video/movie_XX.mp4` → `/app0/movies/movie_XX.mp4`, no `/app0/assets/video` duplicate).
- **`tools/ps4/prepare_movies.py`**: default policy `uniform720`, default out-dir `C:/dgps4-cache/analysis/video_prepared_720`, default output manifest under out-dir so the committed manifest is only rewritten when passed explicitly via `--output-manifest`; added `--wall-seconds` (rejects negative/non-finite) for reproducible manifest bytes; `escalated=0` contract for uniform720, recipe keys (`uniform720_escalated_contract`, `regenerated_from`) and canonical pretty 2-space CRLF serializer; `--verify-only` runs the same strict validation.
- **`tools/ps4/build_movie_pack.py`**: `validate_prepared_manifest(..., manifest_path=...)` allows `movies/prepared_movies_manifest.json` only when byte-identical to the validated manifest; a tampered companion is reported as an error.
- **`scripts/ps4/package_full.py`**: `loose_stage_rel` maps bundle `video/*`/`movies/*` to `movies/*` and rejects path traversal or manifest collisions; `validate_prepared_movies_manifest` validates schema/policy/85 contiguous videos/output_relpath/app0_path/summary escalated=0/pack digest and requires every bundle loose movie to match manifest bytes+SHA-256 with no missing/extra movies; `plan_assets` emits one record per movie plus one `movies/prepared_movies_manifest.json` record (full mode requires the flag, default repo manifest; fixture mode rejects it); `stage_assets` verifies source and staged hashes (dry-run too); `verify_pkg_extract` checks assets/movies buckets separately and reports `movies_files_checked/matched`; report includes `movie_layout=single-/app0/movies`, `assets_video_duplicate_count`, `movie_file_count`, `movie_total_bytes`, `prepared_movies_manifest`; CLI `--prepared-movies-manifest`.
- **`scripts/ps4/ci/build-ps4-full-package.sh`**: passes `PS4_PREPARED_MOVIES_MANIFEST` → `--prepared-movies-manifest` and emits staging movie layout/file counts/bytes (`pkg_extract_movies_files`, `staging_movie_layout`, `staging_asset_file_count`, `staging_asset_total_bytes`, `staging_movie_file_count`, `staging_movie_total_bytes`). Required workflow needles preserved (`validate-workflow.py` OK).
- **Runtime**: `src/runtime/app_assets.cpp` and `src/ps4_app/ps4_runtime_ports.cpp` set `validate_loose_on_mount=false` (packs still SHA-256 verified on mount; loose movies validated lazily; runtime probes `/app0/movies/prepared_movies_manifest.json` first).
- **Boot logo rule**: `src/gameplay/boot_sequence.cpp` adds `istarts_with`, `language_index_for_system_culture` (seeds system cultures `ja*`→JP, `zh-Hans*`→SC) and `logo_variant_for_language` matching the original `GetLocalizedLogoMovie` rule; `tools/assets/compile_config_data.py` updates `_logo_variant_for_language` (`ja`→JP, `zh-Hans`→SC, `zh-CN`/`zh-SG`→SC, all others including `zh-Hant`→EN), regenerated `data/config/boot_config.json`, `data/config/index.json`, `data/config/replay_version.json` and `analysis/config/config_fragment.json` (boot_config SHA-256 `7b163c8d…`, replay_version `5c0aec9c…`, config fragment `af8d1689…` 2,993 B).
- **Boot slice**: `src/bootslice/boot_slice.{h,cpp}` loads `analysis/video/prepared_movies_manifest.json`, validates schema/policy/85 entries/summary/pack digest and cross-checks localized logo index 68/69/70 record against `video_inventory.json` (prepared_verified/prepared_app0_path/prepared_bytes/prepared_sha256/prepared_width/prepared_height); golden updated.
- **Tests**: new `tests/ps4/test_package_full_movies.py` (7 tests: single-layout planning/staging, canonical full+fixture report counts, manifest validation negatives, tampered manifest, extract verification); `tests/assets/test_build_movie_pack.py` updated to 19 tests (uniform720 serializer/recipe/escalated contract, prepare_movies defaults/wall-seconds pins, companion manifest allowance); `tests/runtime/runtime_tests.cpp` canonical 370f53cf pins (85 transcode, 118,386,369 B, `a670e088…`, pretty-CRLF mutation fixtures); `tests/test_fam_integration.cpp` index 51 transcode 1280x720; `tests/runtime_app/test_runtime_app.cpp` mounts single movies layout with no loose `assets/video`; `tests/test_boot_sequence.cpp` culture matrix (ja-JP/zh-CN/zh-SG/zh-Hans-CN → JP/SC, zh-Hant → EN); `tests/bootslice/test_boot_slice.cpp` prepared-manifest cross-check/golden.
- **Docs and gaps**: `docs/architecture/video_runtime.md`, `docs/formats/config_data.md`, `docs/gameplay/boot_state_machine.md`, `docs/ps4/{asset_pipeline,bundle_build,movie_preparation,packaging,runtime_entry,ORIGINAL_VS_PORT_PARITY_AUDIT}.md`, `docs/RELEASE_GAPS.md`, `analysis/release_gaps.json` (PKG-02 drift wording, updated fragment/config hashes, fix09 status).
- **Evidence**: `reports/evidence/fix09/owner/package_full/` (11 tracked files: `package_full_evidence.json` schema `fix09.package-full-evidence/1`, 14,008 B, SHA-256 `016c340f…`; fixture/full `package-report.json`, `pkg.gp4`, `pkg-listentries.txt`, `full-package.pkg-build.txt`, `extracted-uroot-files.txt`; `*.log` files are produced locally and their hashes are recorded in the JSON, not committed because `*.log` is ignored).

## Verification

Environment: fresh Windows RDP (AMD EPYC 9V45, 4 logical CPUs), CPython 3.12.10, CMake + Ninja + MinGW g++ 15.2.0, pinned ffmpeg/ffprobe 9.1 essentials.

```text
python bin\ps4-fetch.py ensure
  SHA256 verified; extracted 107 files into C:\dgps4-cache\original (CORE READY)
ffmpeg.exe   sha256 ed8f66cb877087a96f5bbb40a2944f0e764f2ad8870d5cb647360d912e62bc07 (110,590,976 B)
ffprobe.exe  sha256 df0199f606faa88e9ad192732a7c3987acfb647663534c297772e17730611a08 (110,374,912 B)
canonical payload cache C:\dgps4-cache\analysis\video_prepared_720\movies: 85 files, 118,386,369 B
```

Original extraction (fresh run):

```text
python -X utf8 tools\video\extract_videos.py --ffprobe <cache ffprobe> --ffmpeg <cache ffmpeg> --manifest ..\work\fix09\extracted_manifest_rerun2.json
  rc=0 extracted=85 bytes=484012981 duration=354.183s
  resolutions={'1320x600': 1, '1920x1080': 18, '2560x1440': 66}
  profile_level={'High@L4.2': 17, 'Main@L3.1': 1, 'Main@L4.2': 1, 'Main@L5.0': 66}
  fps={'24/1': 75, '30/1': 10} audio={'aac LC 48000Hz 2ch': 84, 'none': 1}
  ps4_actions={'copy': 18, 'remux_faststart': 1, 'transcode_1080p_h264_l42': 66}
  missing_referenced=0 extracted_unreferenced=0
  manifest=..\work\fix09\extracted_manifest_rerun2.json (401626 bytes, sha256 a33ca8dc…)
  diff vs committed analysis/video/extracted_manifest.json: only /generated_utc (2026-12-29T10:36:36Z vs 2027-01-01T05:40:14Z)
```

Canonical manifest/payload verification (fresh run):

```text
python -X utf8 tools\ps4\prepare_movies.py --verify-only --output-manifest analysis\video\prepared_movies_manifest.json --out-dir C:\dgps4-cache\analysis\video_prepared_720 --policy uniform720
  rc=0 verify: 85/85 outputs OK, 0 errors (ffprobe=True, decode=True, sha256=True, faststart=True, frames=True, fps=True, audio=True)
  manifest: 292017 bytes sha256=370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f policy=uniform720 pack_digest=a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa
python -X utf8 tools\ps4\build_movie_pack.py --verify-only
  rc=0 outputs=85 input=85 size=85 sha256=85 probe=85 faststart=85 ctts=85 frames=85 fps=85 duration=85 audio=85 meta=85 decode=85 errors=0
  bytes: input=484012981 output=118386369 ratio=0.2446; pack_digest=a670e088…; actions={'transcode': 85}
  fragment=analysis\video\video_fragment.json bytes=58168 sha256=b6801f6b… entries=85 wrote=False mode=verify-only
```

Companion manifest acceptance/negative check: with the canonical manifest copied to `C:\dgps4-cache\analysis\video_prepared_720\movies\prepared_movies_manifest.json`, `build_movie_pack.py --verify-only` rc=0; with that companion overwritten by `tampered`, rc=1 and two errors (`does not match prepared manifest … must be byte-identical or absent`, `unexpected files … ['prepared_movies_manifest.json']`).

Host build and C++ tests:

```text
cmake --build ..\work\fix09\build   -> 456 targets OK (log work\fix09\resume_build.log)
dg_runtime_tests            rc=0  checks=6701 failures=0 ALL TESTS PASSED (prepared_manifest_sha256=370f53cf…, pack_digest=a670e088…)
dg_fam_integration_tests    rc=0  16 test(s) run, 0 failed
dg_runtime_app_tests        rc=0  Summary: 18/18 tests passed, 0 failed checks
dg_boot_sequence_tests      rc=0  Summary: 49/49 tests passed, 0 failed checks
dg_boot_slice_tests         rc=0  12 test(s) run, 0 failed
dg_ps4_app_tests            rc=0  all checks passed
dg_ui_tests (from repo cwd) rc=0  passed=58 failed=0 skipped=0 total=58
ctest --test-dir ..\work\fix09\build  -> 140/141 passed in 32.42 s
  1 failed: #22 dg_ui_tests (relative PPM artifact path when cwd=build dir; same binary passes 58/58 from repo cwd as above)
```

Python/CI/tests (fresh runs):

```text
tests\ps4\test_package_full_movies.py   Ran 7 tests in 4.134s   OK
tests\assets\test_build_movie_pack.py   Ran 19 tests in 0.748s  OK  (pinned ffmpeg on PATH + canonical payload cache)
tests\assets\test_build_game_bundle.py  Ran 8 tests in 13.526s  OK
tests\assets\test_compile_config_data.py Ran 32 tests in 1.468s OK
tools\assets\compile_config_data.py --check -> OK: 7 outputs match compiled bytes (5 payloads + index + fragment)
scripts\ps4\ci\validate-workflow.py -> checked .github\workflows\build-ps4.yml (51 steps, 4 pinned actions, toolchain v0.5.4, 0 error(s)); OK
tools\ci\check_release_gaps.py -> Summary: 6 passed, 0 failed (subsystems=15, gates=12, placeholders_unknowns=66, artifacts=15, blockers=8, docs_links_checked=296); RESULT: PASS
```

End-to-end packaging evidence (`reports/evidence/fix09/owner/package_full/package_full_evidence.json`, 14,008 B, SHA-256 `016c340f…`, generated 2026-01-01 `--generated-utc` pinned):

| Mode | Staging | Extract | PKG validation |
|---|---|---|---|
| fixture | `movie_layout=single-/app0/movies`, records 11, assets 10 (24,763 B), movies 1 (`movies/intro.mp4`, 1,503 B), `assets_video_duplicate_count=0`, 17 stage files / 274,526 B | 16 files, 1 movie, `assets_video_count=0` | `pkg_validate` 28/28 OK; `pkg_extract` 15/15 (1/1 movies); PKG 6,619,136 B sha256 `7e7af77e…` |
| full | `movie_layout=single-/app0/movies`, records 96, assets 10 (57,785 B), movies 86 = 85 mp4 + canonical manifest (118,386,369 + 292,017 = 118,678,386 B), `assets_video_duplicate_count=0`, 102 stage files / 118,984,431 B; prepared manifest 292,017 B `370f53cf…` staged at `movies/prepared_movies_manifest.json` | 101 files, 86 movies, `assets_video_count=0`, `has_movies_manifest=true` | `pkg_validate` 28/28 OK; `pkg_extract` 100/100 (86/86 movies), 0 mismatches; PKG 124,321,792 B sha256 `eaa167b2…`; GP4 sha256 `d41dae4d…` |

The full-mode proof bundle uses synthetic packs + the 85 canonical payloads/manifest and `--allow-nonreference-bundle` (`reference_verified=false`, recorded in `bundle.reference`) because the real ~2.5 GiB reference payload bundle is not present on this host; the production CI path passes `--prepared-movies-manifest` with the committed canonical manifest.

Independent helper verification folded into this result (branches/reports on origin; not rubber-stamped):

- agent-22 (H3 + round 2): p95/p93 backport notes, mount hazard proof, original `GetLocalizedLogoMovie` disassembly + 46-assertion verifier, rule patch; H1 independent 45/45 logo cross-check.
- agent-25 (H1/regen): fresh-RDP uniform720 regen 85/85 identical, decoded logo A/V parity PASS (SSIM/PSNR/audio above), manifest serializer byte-exact with pinned wall_seconds; caught C++ test staleness.
- agent-45 (H1 + R3): original pak logo ISO-BMFF/timing evidence; independent canonical C++ test updates verified `dg_runtime_tests` 6708/0, fam 16/16, ctest 141/141.
- agent-48 / agent-54 / agent-58: independent manifest/payload verifiers (85/85), build/test reproduction, stale pin/doc inventory, validator companion-manifest finding, x264 cross-host determinism data.
- agent-54 round 2: combined candidate (a45 tests + a22 logo rule) fresh build 456 targets, runtime 6708/0, fam 16/16, boot_sequence 49/49, ctest 141/141, config tests 32/32, boot CLI culture matrix 20/20 matching original.

## Handoff / Next steps

- **PS4 console items remain PENDING:** real Orbis video decode/playback, boot-logo A/V timing/first frame and user-reported crash proof were not run on hardware. Owners: fix05/fix10 (real PS4 decode backend, P07 DGRS path), fix01/fix02/p95 (entry/crash/first-frame). No console PASS is claimed here.
- **Backport to p95/p93:** branch `5ad3c14a` still has the old `package_full.py` (no `--extra-file-list`, no `--prepared-movies-manifest`) and old runtime mount (`validate_loose_on_mount=true`). Apply the single `/app0/movies` layout + manifest staging + runtime mount change (agent-22 H3 notes in `reports/helpers/fix09-agent-22.md`), then repackage the final PKG to drop 85 duplicate `assets/video` copies + 2 duplicate manifests (118,970,403 B) and regenerate p95 package pins/hashes.
- **Legacy bundle metadata drift (PKG-02):** `analysis/bundle/{bundle_lock,budget_report*,bundle_report}.json` remain stale v1 reference metadata (`7feb5f94…` x10, `b1655f48…` x11, overlay resolutions) and were deliberately not hand-edited. Regenerate with the full ~2.5 GiB payload bundle when available, or keep using `--allow-nonreference-bundle` for freshly built candidate bundles. A deterministic repo-wide pin checker (agent-2) and the non-default `--out-dir` verify-only `source_root` check (agent-34) are active helper slices not required by this fix's acceptance; land them separately if they publish clean branches.
- **Cross-host x264 determinism:** payload bytes differ on some CPUs (EPYC 82/85 or 72/85; Xeon 85/85) while metadata matches; canonical manifest hashes are the contract and verify-only passes 85/85. Producing byte-identical payloads everywhere would require pinning a specific libx264 build/CPU path or relaxing hash-pinned payload regen; manifest bytes reproduce via `--generated-utc 2026-12-31T23:57:58Z --wall-seconds 14.341` when outputs match.
- **Logo policy residual:** original boot logos are 1920x1080 while the canonical uniform720 payloads are 1280x720 (decoded parity ~0.982 SSIM / audio corr 0.995); the original 1080p logos would exceed the uniform720 bundle budget by 18,807,112 B after dedup budget accounting is finalized. Revisit only with a new canonical manifest/package policy and updated budget pins.
- **Boot-slice timer residual:** host slice timer reports 40.55 s vs metadata 40.541667 s (+0.5 tick at 60 Hz); actual elapsed/display timing on hardware needs console capture. Boot slice validates metadata/manifest but does not decode frames; final frame-accurate logo comparison belongs to P01-E/fix01.
- Helpers who finished (a22/a25/a45/a48/a54/a58) should not redo work; active helpers a2/a34/a41 should target the backport/backport-review or tool-contract residual above and deliver on their own `help-fix09` branches.
