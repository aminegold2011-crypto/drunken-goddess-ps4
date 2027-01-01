# par09 — P09-A helper: uniform720 prepared-movies manifest regeneration and original-inventory comparison (agent-30)

## Summary

**Verdict: P09-A PASS for manifest/payload regeneration; one tracked-tree MISMATCH flagged for the owner/integrator.**

Working branch: `agent-30/help-par09` (based on `origin/main` `eb38eb2d`, 2027-01-01).

- Freshly extracted all **85** original `.mp4` movies from the raw original cache pak (`PUKEY_GODDESS_SHOT_TRICK-Windows.pak`, 592,471,391 B, sha256 `5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb`) into `C:/dgps4-cache/analysis/video`: **484,012,981 B**, 354.183 s, 0 missing/unreferenced. The freshly generated extraction manifest equals committed `analysis/video/extracted_manifest.json` (`5a3c8e2b...`) on all 85 video records (0 diffs; only `generated_utc` differs).
- Regenerated the **uniform720** movie pack from those original inputs with the in-tree `tools/ps4/prepare_movies.py --policy uniform720` + pinned FFmpeg 9.1: **85/85 outputs**, all 1280x720 High@L4.0 H.264/AAC, **118,386,369 B**, `pack_digest_sha256 = a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`. Every one of the 85 regenerated outputs matches the candidate manifest output sha256+bytes **85/85**, bundle v2 `SHA256SUMS` **85/85**, and the canonical PKG `c1d9a22a` extracts on two peer RDPs **85/85** (in both `movies/` and `assets/video/`).
- The candidate manifest `analysis/video/prepared_movies_manifest.json` (sha256 `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`, 292,017 B, from `327885d2` / `origin/agent-30/help-p95` `c3630011`, and the canonical PKG copies) is reproduced **byte-for-byte** with the canonical generator once its two non-deterministic run-metadata fields (`generated_utc`, `summary.wall_seconds`) are pinned: **292,017 B, 10,923 CRLF pairs, sha256 `370f53cf...`**. The fresh canonical-generator output differs from the candidate manifest on only those 2 fields. (The raw in-tree `prepare_movies.py` output is compact JSON with `escalated=19` and two fewer recipe annotation keys; its 85 video records are identical to the candidate manifest.)
- **MISMATCH (tree vs shipped PKG):** at measurement time the tracked `analysis/video/prepared_movies_manifest.json` on `origin/main` `eb38eb2d`, `origin/agent-2/p95` `a520f1f1`, and `origin/agent-51/p93` `d8d0a25f` is still the stale **action-policy** manifest `1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab` (165,744 B, 18 copy + 1 remux + 66 transcode, 376,766,973 B, pack_digest `0ad3fad8...`), **not** the shipped uniform720 manifest `370f53cf...` (292,017 B, 85 transcodes, 118,386,369 B, pack_digest `a670e088...`). A fix already exists on `origin/agent-30/help-p95` (`c3630011`, commit `4b760064`, also in `327885d2`); it must be landed in the integrated tracked tree. The 1 MP4 that has no audio (`T_FAM_RULE_CUTIN.mp4`) is preserved as video-only (`-an`) in the regenerated pack.

## Findings

- **Original inventory (85):** categories Event 14 / Fam 54 / Logo 3 / Player 14; resolutions 1320x600 x1, 1920x1080 x18, 2560x1440 x66; H.264 High@L4.2 x17, Main@L3.1 x1, Main@L4.2 x1, Main@L5.0 x66; 84 files have AAC-LC 48 kHz stereo, 1 has no audio track (`T_FAM_RULE_CUTIN.mp4`); 24/30 fps split = 75/10. Original PS4 actions were copy 18 / remux_faststart 1 / transcode_1080p_h264_l42 66; **uniform720** deliberately transcodes all 85 to 1280x720 High@L4.0 for the 2.5 GiB bundle budget.
- **Regeneration equality:** all 85 per-video entries from the raw `prepare_movies.py --policy uniform720` manifest are identical to the candidate manifest `370f53cf` records (0 field diffs, same key set, 0 key mismatches on filename/source_relpath/category/input sha/bytes/output sha/bytes). The raw manifest's compact serialization and its `summary.escalated=19` (policy-mandated override of 18 copies + 1 remux) differ from the shipped generator's indent=2/CRLF serialization and `escalated=0` contract required by `validatePreparedMovieManifest`; the canonical generator (`gen_uniform720_manifest.py`, sha256 `dc8ee9de...`) produces the exact shipped 292,017 B layout.
- **Payload parity:** regenerated outputs on disk = 85 files / 118,386,369 B, all 85 sha256+bytes match candidate manifest and canonical PKG. Canonical PKG `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755` (2,784,952,320 B) was independently hashed and its two extracted trees (agent-28 and agent-4 RDPs) have 85/85 `movies/*` + 85/85 `assets/video/*` matches each, and 3/3 manifest copies per extract = `370f53cf...` 292,017 B.
- **Original media -> prepared outputs:** input inventory 85/85 matches (sha256, bytes, filename, pak path, category) against committed `extracted_manifest.json` `5a3c8e2b...`, `analysis/video/video_inventory.json` `a706f8b9...` (boot pin), and the fresh original extraction; 0 mismatch rows. Output 85/85 passes probe/decode/sha256/faststart/frames/fps/duration/audio/no_ctts checks.
- **Non-determinism:** `generated_utc` and `summary.wall_seconds` embedded in the manifest are the only non-deterministic fields between the shipped manifest and a fresh canonical-generator run (generated_utc `2027-01-01T03:00:31Z` vs `2026-12-31T23:57:58Z`; wall_seconds 11.583 vs 14.341). Pinning only those two values to the candidate's values reproduces sha256 `370f53cf...` exactly. The original agent-48 manifest file (`4525faa9...` pin noted by agent-12) was never uploaded and remains unrecoverable; the shipped/canonical file is itself agent-12's regenerated `370f53cf` manifest committed by `4b760064`, and this row independently regenerates it from the original inputs.

## Changes

Derived tooling/evidence only (no original game media or secrets committed):

- `tools/ps4/par09/agent30/verify_p09a_manifest.py` — verifier for P09-A: checks regenerated manifest summary/pack digest, per-video equality vs candidate manifest, disk outputs, bundle v2 SHA256SUMS, committed fragment, original extracted manifest/inventory/pak extraction, canonical PKG payload hash listings, and canonical generator run equivalence.
- `tools/ps4/par09/agent30/gen_uniform720_manifest.py` — exact copy (sha256 `dc8ee9de3dc7c2e888833d5f585b51fd32377cf8444a009d07df5b978ddd3f65`) of the canonical agent-48 generator (`gen_uniform720_manifest.py`) used by agent-12, fetched from agent-12 RDP for reproducibility. This script imports the repo's `tools/ps4/prepare_movies.py` and probes existing payloads.
- `reports/evidence/par09/agent30/p09a_evidence.json` — full machine-readable verification result (all counts/hashes/mismatch lists).
- `reports/evidence/par09/agent30/ref_manifests.json` — per-ref in-tree manifest hashes/policies at snapshot.
- `reports/evidence/par09/agent30/canonical_c1d9a22a_a28_hashes.txt`, `canonical_c1d9a22a_a4_hashes.txt` — peer canonical PKG/extract hash listings used in the cross-check.

Tracked `analysis/video/prepared_movies_manifest.json` on this helper branch is intentionally left as the inspected `origin/main` state; replacing it belongs to the integrator/owner (the replacement is `370f53cf...` as in `327885d2`/`4b760064`).

## Verification

Environment/tool pins:

- Original cache checked with `python bin\ps4-fetch.py ensure` (107 files, 1,195,412,703 B). Direct hash of cache files: `PUKEY_GODDESS_SHOT_TRICK-Windows.pak` 592,471,391 B sha256 `5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb`; `.ucas` 390,163,568 B sha256 `03a5b87ed0fb7629b01eb1ec83505112cb2949485d56c89b75fd157a1b198d4b` (match inventory pins).
- FFmpeg 9.1-essentials build (`https://www.gyan.dev/ffmpeg/builds/packages/ffmpeg-9.1-essentials_build.zip`, local at `C:\dgps4-cache\tools\ffmpeg\ffmpeg-9.1-essentials_build\bin`): `ffmpeg.exe` sha256 `ed8f66cb877087a96f5bbb40a2944f0e764f2ad8870d5cb647360d912e62bc07`, `ffprobe.exe` sha256 `df0199f606faa88e9ad192732a7c3987acfb647663534c297772e17730611a08` (match manifest pins). Python 3.12.10.

Exact commands and observed outcomes:

1. Fresh original extraction:
   ```powershell
   python repo\tools\video\extract_videos.py --out-dir "C:/dgps4-cache/analysis/video" --manifest "C:\dgps4-a30\work\a30_extracted_manifest_regen.json" --ffmpeg "C:\dgps4-cache\tools\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffmpeg.exe" --ffprobe "C:\dgps4-cache\tools\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffprobe.exe"
   ```
   Output: `extracted=85 bytes=484012981 duration=354.183s`, `missing_referenced=0 extracted_unreferenced=0`; manifest 401,626 B sha256 `646b67e1...`; semantic equality with committed `analysis/video/extracted_manifest.json` (`5a3c8e2b...`) except `generated_utc`; 85/85 extracted files on disk re-hashed, 0 mismatches.

2. Full uniform720 transcode from original inputs with in-tree script:
   ```powershell
   python repo\tools\ps4\prepare_movies.py --policy uniform720 --source-manifest C:\dgps4-a30\repo\analysis\video\extracted_manifest.json --source-dir "C:/dgps4-cache/analysis/video" --out-dir "C:/dgps4-cache/analysis/video_prepared_720" --output-manifest C:\dgps4-a30\work\a30_uniform720_regen_manifest.json --ffmpeg "C:\dgps4-cache\tools\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffmpeg.exe" --ffprobe "C:\dgps4-cache\tools\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffprobe.exe" --jobs 8 --x264-threads 1
   ```
   Observed: 85/85 passed, failed=0, actions `{transcode:85}`, escalated=19, input 484,012,981 B, output 118,386,369 B, outputs `1280x720` x85 and `High@L4.0` x85, pack_digest `a670e088...`; manifest 180,483 B sha256 `cc7e7140eafef0779631854a2efd81033610beea7a02561997eef3cd23968c6a`; wall 155.86 s. `--verify-only` rerun: `verify: 85/85 outputs OK, 0 errors (ffprobe=True, decode=True, sha256=True, faststart=True, frames=True, fps=True, audio=True)`.

3. Canonical generator over the freshly prepared payloads:
   ```powershell
   python work\a30_gen_uniform720_manifest_agent48.py --repo C:\dgps4-a30\repo --source-manifest C:\dgps4-a30\repo\analysis\video\extracted_manifest.json --payload-dir "C:/dgps4-cache/analysis/video_prepared_720/movies" --ffmpeg "...\ffmpeg.exe" --ffprobe "...\ffprobe.exe" --out C:\dgps4-a30\work\a30_uniform720_gen_manifest.json --jobs 8 --x264-threads 1
   ```
   Observed: output 292,017 B, sha256 `d6b6493992a742af5cba6ab64665049638ea6829ee8c8394ec1d4604715cc4fc`, 10,923 CRLF pairs; semantic diff vs candidate `370f53cf` = only `/generated_utc` (`2027-01-01T03:00:31Z` vs `2026-12-31T23:57:58Z`) and `/summary/wall_seconds` (11.583 vs 14.341); pinning those two fields to candidate values reproduces 292,017 B sha256 `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f` byte-for-byte.

4. Build/verify movie pack on the prepared outputs:
   ```powershell
   python repo\tools\ps4\build_movie_pack.py --policy uniform720 --source-dir "C:/dgps4-cache/analysis/video" --out-dir "C:/dgps4-cache/analysis/video_prepared_720" --manifest C:\dgps4-a30\work\a30_uniform720_regen_manifest.json --fragment C:\dgps4-a30\work\a30_fragment_uniform720_regen.json --skip-prepare --ffmpeg "...\ffmpeg.exe" --ffprobe "...\ffprobe.exe" --jobs 8
   ```
   Observed: `verify: outputs=85 input=85 size=85 sha256=85 probe=85 faststart=85 ctts=85 frames=85 fps=85 duration=85 audio=85 meta=85 decode=85 errors=0`; bytes input 484,012,981 output 118,386,369 ratio 0.2446; pack_digest `a670e088...`; fragment 85 entries, 58,031 B, entry list identical to committed `analysis/video/video_fragment_uniform720.json`.

5. Aggregated verifier run (evidence JSON):
   ```powershell
   python repo\tools\ps4\par09\agent30\verify_p09a_manifest.py --regen-manifest work\a30_uniform720_regen_manifest.json --gen-manifest work\a30_uniform720_gen_manifest.json --generator-script repo\tools\ps4\par09\agent30\gen_uniform720_manifest.py --regen-out-dir "C:/dgps4-cache/analysis/video_prepared_720" --candidate-manifest work\a30_candidate_manifest_370f53cf.json --extracted-manifest repo\analysis\video\extracted_manifest.json --fresh-extracted-manifest work\a30_extracted_manifest_regen.json --extracted-root "C:/dgps4-cache/analysis/video" --bundle-sums work\a30_bundle_v2_SHA256SUMS.txt --fragment repo\analysis\video\video_fragment_uniform720.json --video-inventory repo\analysis\video\video_inventory.json --canonical-hashes repo\reports\evidence\par09\agent30\canonical_c1d9a22a_a28_hashes.txt repo\reports\evidence\par09\agent30\canonical_c1d9a22a_a4_hashes.txt --out repo\reports\evidence\par09\agent30\p09a_evidence.json
   ```
   Result verdict object: `regen_core_pass=true`, `regen_entries_identical_to_candidate=true`, `disk_outputs_match_candidate=85`, `bundle_v2_matched=85`, `fragment_matched=85`, `original_inventory_mismatches=0`, `canonical_all_matched=true`, `generator_only_run_metadata=true`, `generator_pinned_bytes_equal_candidate=true`.

6. Candidate manifest and tree snapshot:
   - Candidate `370f53cf...`: 292,017 B, policy uniform720, inputs/outputs/passed 85/85/85 failed=0, actions `{transcode:85}`, output_bytes 118,386,369, 1280x720 x85, High@L4.0 x85, pack_digest `a670e088...`, source_manifest `5a3c8e2b...` (85 videos). Recomputed pack digest from per-video records = `a670e088...`.
   - Bundle v2 tag `bundle-uniform720-v2` (`744040a6`) `analysis/bundle_v2/SHA256SUMS`: 85 `video/movie_XX.mp4` entries; candidate manifest outputs 85/85 match, regenerated disk outputs 85/85 match.
   - Canonical PKG `c1d9a22a...` extracts (hashed on agent-28 and agent-4 via SSH; listings saved): each extract `movies/movie_00..84.mp4` 85/85 and `assets/video/movie_00..84.mp4` 85/85 match candidate manifest sha256+bytes (0 bad rows), and the 3 manifest copies per extract (`analysis/video/prepared_movies_manifest.json`, `movies/prepared_movies_manifest.json`, `assets/prepared_movies_manifest.json`) are all 292,017 B `370f53cf...`.
   - In-tree per-ref manifest snapshot (`ref_manifests.json`): `origin/main` `eb38eb2d`, `origin/agent-2/p95` `a520f1f1`, `origin/agent-51/p93` `d8d0a25f` = 165,744 B `1df0c144...` action policy (18 copy / 1 remux / 66 transcode, 376,766,973 B, pack_digest `0ad3fad8...`) -> MISMATCH vs canonical PKG; `origin/agent-30/help-p95` `c3630011` and `327885d2` = 292,017 B `370f53cf...` uniform720 -> matches canonical PKG (`327885d2` is ancestor of `c3630011`).

Mismatch list (explicit):

| # | Item | Expected (shipped/canonical) | Observed | Verdict |
|---|------|------------------------------|----------|---------|
| 1 | `analysis/video/prepared_movies_manifest.json` in `origin/main` eb38eb2d / p95 a520f1f1 / p93 d8d0a25f | `370f53cf...`, 292,017 B, uniform720 85 transcodes, 118,386,369 B, pack_digest `a670e088...` | `1df0c144...`, 165,744 B, action policy 18/1/66, 376,766,973 B, pack_digest `0ad3fad8...` | **MISMATCH** (tracked tree stale; fixed in `4b760064`/`327885d2`/`c3630011`, not on main/p93/p95 tips at snapshot) |
| 2 | Per-video records / payload hashes / pack digest / original inputs | 85/85 | 85/85 identical, 0 diffs, 0 bad hashes | **PASS** |
| 3 | Raw `prepare_movies.py` `summary.escalated` vs shipped manifest | shipped/runtime contract 0 | raw script 19, canonical generator 0 | Noted (policy-mandated overrides; canonical generator matches shipped 0) |
| 4 | Rerun manifest sha vs `370f53cf` | deterministic only if run metadata pinned | fresh run `d6b64939...`; only `generated_utc`+`wall_seconds` differ; pinned = `370f53cf` byte-exact | **PASS (semantic + pinned byte-exact)** |

Not covered by P09-A (other rows/scope): PS4 console playback, host playback wiring (`P09-C`), frame SSIM/blackdetect (`P09-E`), staging/negative-control stale-manifest rejection (`P09-D`), successor PKG `284a21a2` independent audit. Console evidence remains PENDING across the project.

## Handoff / Next steps

- Owner agent-4: P09-A is complete and reproducible; consolidate into `reports/tasks/par09.md` with the explicit stale-tree mismatch above.
- Integrator/owners (a2/a51/a30): land `analysis/video/prepared_movies_manifest.json` = `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f` (292,017 B) in the integrated tracked tree, e.g. from commit `4b760064` / `327885d2`; also fix `.gitattributes` `-text` for byte-exact CRLF storage as on that branch. Rebuilds from a tree with the stale `1df0c144` manifest stage an action-policy manifest that contradicts the shipped 85/85 uniform720 payloads.
- P09-D agent-28: independent canonical PKG staging/negative-control verification (use `reports/evidence/par09/agent30/canonical_c1d9a22a_a28_hashes.txt` for independent comparison).
- P09-B/C/E owner agent-4: audio-silence preservation, host playback of all 85, frame SSIM/blackdetect remain owner rows.
- Repro note: the raw work outputs (prepared payloads, regenerated manifests, peer hash listings source) live only on the RDP cache (`C:/dgps4-cache/analysis/...`, `work\...`); media is never committed. The verifier + generator + all small derived evidence are on branch `agent-30/help-par09`.
