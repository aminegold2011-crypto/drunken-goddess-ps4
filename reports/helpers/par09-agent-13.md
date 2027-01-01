# par09 — P09-B helper: original-vs-prepared movie metadata, streams and decoded samples (agent-13)

## Summary

- **Helper / row:** agent-13, HELPER on `par09`, independently taking **P09-B** (metadata/streams/durations/codecs + decoded audio PCM and sampled video frames, original vs prepared uniform720). Not duplicating P09-A (agent-30) or P09-D (agent-28).
- **Branch / base:** `agent-13/help-par09` from `origin/main` `b4908bf5`; report `reports/helpers/par09-agent-13.md`; tool `tools/ps4/par09/agent13/verify_p09b_media.py` (1,310 lines, 63,706 B, sha256 `8f20978d02fedfdc1287913fb6b118369c37b14fec3d841afdfd7c9a5d02f35c`).
- **Verdict: PASS — 0 mismatches across 85/85 movies** for the shipped canonical uniform720 prepared movies (canonical PKG `c1d9a22a…` extract) against a fresh extraction of all 85 original movies from the shipping Windows pak (`5ce71aed…`). Evidence: `reports/evidence/par09/agent13/p09b_media_evidence.json` (762,259 B, sha256 `0c20403be806c4539d18bdea60d169cd113d7b8715b477f92d7d4252db7007df`, generated 2027-01-01T03:37:10Z, elapsed 123.6 s).
- **Independent reproduction of the owner's P09-B headline:** 81/84 original tracks digitally silent and preserved silent (all-zero PCM both original and prepared); only movies 68/69/70 (`T_PRERENDER_OP_EN/JP/SC.mp4`) audible; for all three, interleaved-stereo flat correlation at lag 0 = **0.99514**, SNR = **20.1335 dB**, gain 1.00085, best lag **0 samples** (mono downmix: corr 0.997539, SNR 23.0836 dB). These match the owner-reported 0.99514 / 20.13 dB / lag 0 exactly; my independent tool additionally verifies streams, boxes, full decode, frame counts and sampled frames for all 85 movies.
- **Negative control:** same tool on a scratch copy with movie_00 blackened and movie_68 audio silenced (all manifest/PKG/eboot pins still valid) returned **MISMATCH with 20 mismatches** across the 2 tampered movies (`p09b_negative_control.json`, 32,810 B, sha256 `7ce4fa83c341aa913517ae663ef973b8ec4740cff649a5899e9f97208b80e6be`) — the checker is not vacuous.
- **Scope:** host-side original-vs-prepared media analysis only. PS4 console decode/playback remains P09-C/console-PENDING (owner row), and dense full-frame SSIM/PSNR remains P09-E (owner row). No original media is committed; evidence is derived hashes/metrics only.

## Findings

### 1. Provenance / pins (all verified in-session)

| Item | Expected pin | Observed |
|---|---|---|
| Original shipping pak | `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks\PUKEY_GODDESS_SHOT_TRICK-Windows.pak`, 592,471,391 B | sha256 `5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb` |
| Canonical PKG | 2,784,952,320 B | sha256 `c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755` |
| Canonical extract `eboot.bin` | `38ff5b9e…` | sha256 `38ff5b9ef7352b13c3d36c1678b983803f69380ab7b27dea4418f623e5d1eb70` |
| Shipped `movies/prepared_movies_manifest.json` | `370f53cf…`, 292,017 B | sha256 `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`, 292,017 B, `policy=uniform720`, `actions={transcode:85}` |
| Recomputed `pack_digest_sha256` from manifest records | `a670e088…` | `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa` |
| `analysis/video/extracted_manifest.json` (committed) | `5a3c8e2b…` | sha256 `5a3c8e2bcfc87cea16d02f59fcb49260259365f12ca03a1c0518b3669f0f7a9b`, 401,626 B |
| `analysis/video/video_inventory.json` (committed) | `a706f8b9…` | sha256 `a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817`, 491,557 B |
| FFmpeg / FFprobe 9.1-essentials (gyan.dev zip sha256 `b9bbbb3a…`, 119,467,219 B) | ffmpeg `ed8f66cb…`, ffprobe `df0199f6…` | ffmpeg.exe sha256 `ed8f66cb877087a96f5bbb40a2944f0e764f2ad8870d5cb647360d912e62bc07`; ffprobe.exe sha256 `df0199f606faa88e9ad192732a7c3987acfb647663534c297772e17730611a08` |
| Fresh original extraction | 85 files, 484,012,981 B | `extracted=85 bytes=484012981 duration=354.183s`, `missing_referenced=0 extracted_unreferenced=0`, `references 85/85`; fresh manifest `D:\par09_a13\extracted_manifest_fresh.json` 401,368 B sha256 `3f8b682557928a98dd7d52199cb6a297823c4ba84b18f2a8bc63a5114a316868`; semantic diff vs committed manifest = **0** after ignoring `generated_utc`, `extraction.out_dir`, `videos[*].extracted_path` |
| Canonical prepared payloads on disk | 85 files, 118,386,369 B | 85/85 disk sha256+bytes equal manifest `output` records (0 mismatches); directory total 118,678,386 B = 118,386,369 + manifest 292,017 |
| Original inventory cross-check | 85 entries | 85/85 fresh original sha256 found in `video_inventory.json`; prepared manifest `inputs` 85/85 equal fresh original sha256+bytes |

### 2. Metadata / streams: original (fresh ffprobe) vs prepared (canonical PKG extract)

- **ffprobe success 85/85 original, 85/85 prepared** (0 probe errors). Probe-vs-manifest diffs: original vs manifest input **0**, prepared vs manifest output **0** (checked fields: width/height/codec/profile/level/pix_fmt/fps/nb_frames/duration/video/audio bitrates/audio codec/profile/rate/channels/audio duration/size/format bitrate).
- **Original distribution (observed fresh):** resolutions `1320x600:1, 1920x1080:18, 2560x1440:66`; fps `24/1:75, 30/1:10`; H.264 profiles/levels `Main@L3.1:1, Main@L4.2:1, Main@L5.0:66, High@L4.2:17`; audio AAC-LC 48 kHz stereo on 84, no audio on 1 (`movie_51` = `T_FAM_RULE_CUTIN.mp4`); total 484,012,981 B; total decoded frames 8,811.
- **Prepared distribution:** all 85 are 1280x720 H.264 High@L4.0 yuv420p, `has_ctts=false`, faststart `moov` before `mdat`, 118,386,369 B, total decoded frames 8,811. Stream-pair contract checks (`width==1280`, `height==720`, `High@L4.0`, pix_fmt, `<=1920x1080 L4.2`, faststart, no ctts, audio codec AAC-LC 48 kHz stereo, format/audio/video start times) had **0 failures**.
- **Original vs prepared timing/frame parity:** maximum absolute container duration delta = **0.042 ms** (movie_51: 1.749958 s original vs 1.750000 s prepared; all other 84 movies 0.000 ms). Per-movie fps equal for all 85; container `nb_frames` equal for all 85; decoded frame count (`ffprobe -count_frames`) equal for all 85 (8,811 = 8,811) and equals container `nb_frames` for every original and prepared file.
- **Box properties (informational, not failures):** original `movie_51` is the only original with `moov` after `mdat` (non-faststart) and original `movie_00` is the only one with a `ctts` box; the uniform720 prepared outputs are all faststart without `ctts`. Manifest box fields (`has_ctts`, `top_level_boxes`, `sync_samples`) match observed prepared boxes for all 85 (0 diffs; prepared `sync_samples` range 1–59).
- **Full decode integrity:** `ffmpeg -v error -xerror -nostdin -i <file> -map 0:v:0? -map 0:a:0? -f null -` succeeded with empty stderr for **170/170** files (85 original + 85 prepared): 0 decode failures.

### 3. Decoded audio samples (PCM s16le 48 kHz stereo, mono downmix for lag search)

- **81/84 tracks are digitally silent in the original and stay digitally silent in the prepared file:** all 81 original PCM hashes are all-zero (total nonzero samples 0, peak 0.0 LSB, rms 0.0 LSB), and all 81 prepared PCM hashes are all-zero as well (total nonzero samples 0, peak 0.0 LSB). Silent-preservation failures: **none**. The 85th movie (`movie_51`) has no audio stream in either original or prepared (0 tracks).
- **Audible tracks: movies 68, 69, 70 = `T_PRERENDER_OP_EN.mp4`, `T_PRERENDER_OP_JP.mp4`, `T_PRERENDER_OP_SC.mp4`** (all 40.541667 s, 1,946,000 samples/channel, peak 32768.0 LSB both sides):
  - Original PCM sha256 (identical for 68/69/70): `4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc`; RMS 13461.9593 LSB.
  - Prepared PCM sha256 (identical for 68/69/70): `47bc16ebf0511e97142ab8a88466c56d91244e847799e3f763ac81e30a86b815`; RMS 13385.189 LSB.
  - Stereo-flat (interleaved L,R mean-removed) correlation at lag 0 = **0.99514**, SNR = **20.1335 dB**, gain = **1.00085**, for each of 68/69/70. Mono downmix correlation = **0.997539**, SNR = **23.0836 dB**. Best cross-correlation lag over ±4,800 samples (±100 ms) = **0 samples** for all three.
  - Methodology note: reporting both stereo-flat and mono-downmix metrics resolves why independent runs can differ slightly; the stereo-flat numbers reproduce the owner's 0.99514 / 20.13 dB exactly.
- Length delta (prepared − original samples/channel) = **0** for all 84 audio tracks.

### 4. Decoded video sample frames (3 samples per movie at the 10/50/90 % frame indices)

- **Sampling rule:** frame indices `round((N-1)*f)` for `f ∈ {0.1, 0.5, 0.9}`; timestamp = `(frame_index + 0.5) / fps` (mid-frame, avoiding frame-boundary seek ambiguity); both original and prepared are decoded at the same frame index. Frame is rendered at 160×90 with `scale=160:90:force_original_aspect_ratio=decrease:flags=area,pad=160:90:(ow-iw)/2:(oh-ih)/2:black` (aspect-preserving scale+pad for both files).
- **254 sampled frame pairs** across 85 movies (84 movies × 3 samples; movie_29 `T_FAM_STANDBY_A_TYPEA_CLOSE.mp4` has only 2 frames so its 3 fractions dedupe to frame indices [0, 1] → 2 samples; ffprobe/decoded frame count 2 both sides).
- **Introduced black / blank frames: 0/254.** `introduced_black_frames = []`, `frame_black_mismatch = []`.
- **Matched black frames: 2** — movie_05 `T_PRERENDER_PUKEY.mp4` frame 62 (t=2.083333 s, luma mean 1.169 original / 1.168 prepared, std 0.264 / 0.277) and movie_06 `T_PRERENDER_PUKEY_CORRIDO.mp4` frame 62 (t=2.083333 s, luma mean 1.060 / 0.967, std 0.342 / 0.359). These are original fade-to-black frames present in both files, not transcode black frames.
- **Flat / near-constant frame pairs: 10/254** (luma std < 1 in both, so Pearson correlation is not defined; MAE is the meaningful metric). They are solid/near-black frames: movies 3, 5, 6, 35, 45, 47, 51 (×2), 81, 82. MAE across these flat pairs = **0.000–0.168** (solid frames e.g. luma 155.979 or 157.246 match exactly, MAE 0.0); the remaining **244** pairs have non-flat correlation computed.
- **Non-flat sampled frame agreement:** across all non-flat pairs, minimum effective correlation = **0.977324**, maximum effective MAE = **6.917 / 255**. All of the worst values belong to the single 1320×600 movie (movie_00, below); excluding movie_00, the next-lowest correlation is **0.993833** (movie_09 frame 242, MAE 0.065) and the next-highest MAE is **0.984**.
- **Letterbox observation for movie_00 `T_EVENT_010_090.mp4` (1320×600, 2.2:1 → 1280×720 uniform720):** the prepared frame carries top/bottom letterbox bars; active (non-bar) rows detected = 72 of 90 (rows 8..79) in all 3 samples. Active-region correlation = **0.978553 / 0.977341 / 0.977324**, active MAE = **6.635 / 6.917 / 6.915** (full-frame corr 0.985813 / 0.984817 / 0.984803, MAE 5.308 / 5.534 / 5.532). This is consistent with the documented `prepare_movies.py` uniform720 recipe (`scale=1280:720:force_original_aspect_ratio=decrease:force_divisible_by=2,pad=1280:720:(ow-iw)/2:(oh-ih)/2:black`) and preserves the original 2.2:1 picture rather than stretching it; no content is missing or blacked out. Movie_05 had 1 sample (frame 34) with 89/90 active rows (threshold edge, corr 0.999829, MAE 0.458). Flagged as INFO in evidence, not a P09-B mismatch; P09-E's full-frame SSIM/PSNR should account for the bars.

### 5. Negative control (verifier sensitivity proof)

Scratch copies in `D:\par09_a13\neg_prep\` (not committed):
- `movie_00.mp4`: original shipped prepared payload re-encoded to full black (`drawbox` fill, libx264 High@L4.0) → 4,457 B, sha256 `6d4fe3b3b8c1aa4750585e0d25c7a3190012b46f82558a77a221811d01d6edf5`.
- `movie_68.mp4`: original shipped prepared video stream copied, audio replaced with silent AAC-LC 48 kHz stereo (`anullsrc`) → 19,937,389 B, sha256 `97b47f2513090f19a16d5f5e4a85960215873211365d9a2f172b59fc258b8def`.

Run with the **shipped** manifest `370f53cf…` (`--prepared-dir D:\par09_a13\neg_prep --only-indices 0,68`); all global pins remained true (manifest sha/bytes, pack_digest a670e088, committed extracted manifest 5a3c8e2b, inventory a706f8b9, PKG c1d9a22a, eboot 38ff5b9e). Result: **MISMATCH, 20 mismatches, elapsed 19.8 s**:
- movie_00 (14 mismatches): `prepared_payload` (size/sha), 2× `probe_prep_vs_manifest` (`size`, `video_bit_rate`), `prepared_box_vs_manifest` (`has_ctts`), `stream_pair` `prepared_contract:no_ctts`, 3× `black_frame_introduced`, 3× `black_frame_mismatch`, 3× `sampled_frame_mae_high` (104.13–105.384).
- movie_68 (6 mismatches): `prepared_payload` (size/sha), 3× `probe_prep_vs_manifest` (`audio_duration` 40.541667→40.533333, `audio_bit_rate`, `size`), `stream_pair` `audio_duration_delta_ms −8.334`, `audio_audible` stereo-flat corr 0.0 / SNR 0.0.
Evidence: `reports/evidence/par09/agent13/p09b_negative_control.json` (32,810 B, sha256 `7ce4fa83c341aa913517ae663ef973b8ec4740cff649a5899e9f97208b80e6be`).

### 6. Known mismatches / observations outside P09-B row scope (cross-reference only)

- **Tracked manifest stale (pre-existing, already flagged by P09-A agent-30 / P09-D agent-28):** `analysis/video/prepared_movies_manifest.json` on this branch base `b4908bf5` is sha256 `1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab`, 165,744 B (stale action-policy manifest) while the shipped canonical manifest is `370f53cf…`, 292,017 B. Fix exists on `origin/agent-30/help-p95` (`c3630011`). Does not affect the shipped prepared payloads verified here; recorded in evidence `notes` as `known_mismatch_crossref`.
- **Original movie_00 has `ctts`; original movie_51 is non-faststart.** Both are properties of the original files; prepared outputs are all faststart/no-ctts (contract satisfied), so these are informational only.
- **P09-C / console decode not covered here:** this row did not re-test the PS4 ELF decode backend (owner's claim: canonical ELF `a1b86d9f`/eboot `38ff5b9e` has WelsDecode=0/OpenH264 OFF; successor `881542f9`/eboot `18424a6a` has OpenH264 ON). PS4 hardware playback remains PENDING.
- **P09-E full-frame SSIM/PSNR** remains the owner's row; my 3-sampled-frames/movie luma metrics are complementary decoded-sample evidence, not a replacement for all-frame SSIM.

## Changes

Added (only these files; no source/runtime/game media changed):
- `tools/ps4/par09/agent13/verify_p09b_media.py` — standalone verifier (Python 3.12 + numpy 2.6.0; shells out to pinned ffmpeg/ffprobe 9.1). Implements: manifest pin + pack_digest recomputation; fresh-vs-committed extracted manifest semantic diff; original inventory hash cross-check; prepared disk payload hash/bytes vs manifest; per-movie ffprobe flatten vs manifest input/output; MP4 box parser (faststart, ctts, stss sync-sample count, top-level boxes); original-vs-prepared stream contract checks; full decode + exact frame count; PCM s16le decode + stereo-flat/mono correlation/SNR/FFT lag; mid-frame sampled video frames with aspect-preserving scale+pad, luma stats/correlation/MAE, active-region detection and black-frame classification; `--only-indices` for targeted negative controls.
- `reports/evidence/par09/agent13/p09b_media_evidence.json` — full 85-movie evidence (762,259 B, sha256 `0c20403b…`).
- `reports/evidence/par09/agent13/p09b_negative_control.json` — 2-movie tampered-media negative control (32,810 B, sha256 `7ce4fa83…`).
- `reports/helpers/par09-agent-13.md` — this report.

Scratch artifacts (not committed, on D: only): `D:\par09_a13\ffmpeg\ffmpeg-9.1-essentials_build\` (zip + extracted pinned binaries), `D:\par09_a13\original_video\` (fresh 85-file original extraction, 484,012,981 B), `D:\par09_a13\extracted_manifest_fresh.json`, `D:\par09_a13\neg_prep\` (tampered copies).

## Verification

Commands actually run (PowerShell, cwd `C:\dgps4-a13\repo` unless noted):

1. Pin the pinned FFmpeg build (already extracted at `D:\par09_a13\ffmpeg\ffmpeg-9.1-essentials_build\bin\`):
   - `Get-FileHash ffmpeg.exe` → `ed8f66cb…`; `ffprobe.exe` → `df0199f6…`; `ffmpeg -version` → `ffmpeg version 9.1-essentials_build-www.gyan.dev`.
   - `python -m pip install numpy` → numpy 2.6.0; Python 3.12.10.
2. Fresh original extraction from the shipping pak (59.3 s):
   ```
   python tools\video\extract_videos.py --pak C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks\PUKEY_GODDESS_SHOT_TRICK-Windows.pak --out-dir D:\par09_a13\original_video --manifest D:\par09_a13\extracted_manifest_fresh.json --ffmpeg D:\par09_a13\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffmpeg.exe --ffprobe D:\par09_a13\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffprobe.exe
   ```
   Output: `extracted=85 bytes=484012981 duration=354.183s`; `resolutions={'1320x600': 1, '1920x1080': 18, '2560x1440': 66}`; `profile_level={'High@L4.2': 17, 'Main@L3.1': 1, 'Main@L4.2': 1, 'Main@L5.0': 66}`; `fps={'24/1': 75, '30/1': 10} audio={'aac LC 48000Hz 2ch': 84, 'none': 1}`; `ps4_actions={'copy': 18, 'remux_faststart': 1, 'transcode_1080p_h264_l42': 66}`; `missing_referenced=0 extracted_unreferenced=0`.
3. Full P09-B verification run (123.6 s, 8 workers):
   ```
   python tools\ps4\par09\agent13\verify_p09b_media.py --repo . --original-dir D:\par09_a13\original_video --fresh-extracted-manifest D:\par09_a13\extracted_manifest_fresh.json --prepared-dir "D:\par01_a13\canonical\extract\extract\uroot\movies" --prepared-manifest "D:\par01_a13\canonical\extract\extract\uroot\movies\prepared_movies_manifest.json" --pkg-sha256 c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755 --pkg-bytes 2784952320 --eboot "D:\par01_a13\canonical\extract\extract\uroot\eboot.bin" --ffmpeg D:\par09_a13\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffmpeg.exe --ffprobe D:\par09_a13\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffprobe.exe --jobs 8 --out reports\evidence\par09\agent13\p09b_media_evidence.json
   ```
   Output: `P09B_VERDICT PASS mismatches= 0 elapsed= 123.7`; `movies: 85, probe_ok: 85, probe_errors: 0, probe_orig_vs_manifest_diffs: 0, probe_prep_vs_manifest_diffs: 0, stream_pair_failures: 0, decode_fail_orig: [], decode_fail_prep: [], frame_count_mismatch: [], orig_read_frames_total: 8811, prep_read_frames_total: 8811, original_faststart_false: [51], duration_delta_ms_abs_max: 0.042, audio_tracks_total: 84, audio_silent_orig: 81, audio_silent_prep: 81, audio_silent_not_preserved: [], audio_audible: [68, 69, 70], audio_other: [], audio_corr: {68:0.99514, 69:0.99514, 70:0.99514}, audio_snr: {68:20.1335, 69:20.1335, 70:20.1335}, audio_lags: {68:0, 69:0, 70:0}, introduced_black_frames: [], sampled_frames_total: 254, sampled_frames_flat_pairs: 10, sampled_frame_active_region_frames: 4, frame_black_mismatch: [], sampled_frame_effective_corr_min: 0.977324, sampled_frame_effective_mae_max: 6.917, prepared_contract_failures: []`.
4. Negative control run (19.8 s):
   ```
   # generated tampered copies with pinned ffmpeg (commands shown above in Finding 5)
   python tools\ps4\par09\agent13\verify_p09b_media.py --repo . --original-dir D:\par09_a13\original_video --fresh-extracted-manifest D:\par09_a13\extracted_manifest_fresh.json --prepared-dir D:\par09_a13\neg_prep --prepared-manifest "D:\par01_a13\canonical\extract\extract\uroot\movies\prepared_movies_manifest.json" --pkg-sha256 c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755 --pkg-bytes 2784952320 --eboot "D:\par01_a13\canonical\extract\extract\uroot\eboot.bin" --ffmpeg D:\par09_a13\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffmpeg.exe --ffprobe D:\par09_a13\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffprobe.exe --jobs 4 --only-indices 0,68 --out reports\evidence\par09\agent13\p09b_negative_control.json
   ```
   Output: `P09B_VERDICT MISMATCH mismatches= 20` with the areas/counts listed in Finding 5; JSON `verdict=MISMATCH`, `manifest_provenance` pins all `pin_ok=true`.
5. Hash checks run directly: `Get-FileHash` on original pak (`5ce71aed…`), canonical PKG (`c1d9a22a…`), eboot (`38ff5b9e…`), shipped manifest (`370f53cf…`), committed manifests/inventory, evidence JSONs.

What did not work / was fixed during verification (recorded for honesty; these were checker artifacts, not game mismatches):
- First tool draft blindly flagged `prepared_black` frames; at old t=2.1 s it flagged movies 5/6 even though the original sampled frame is also black (both are original fade-to-black). Fixed: flag only **introduced** black (`prepared_black && !original_black`), and record matched black frames as INFO.
- First draft treated original non-faststart (`movie_51`) as a mismatch; the original is non-faststart and the port fixes it. Fixed: original box properties are informational; only the prepared faststart/no-ctts contract is enforced.
- First draft sampled at raw duration fractions (e.g., t=0.2917 s = frame 7 boundary at 24 fps), which produced apparent low correlation (0.54) on movies 41/43/61–63 due to landing on opposite sides of a frame boundary; also used stretch scaling for 160×90 which distorted 1320×600 movie_00 (MAE 37 vs active-region ~6.7) and computed Pearson on flat/solid frames (corr 0). Fixed: sample at mid-frame timestamps by frame index, aspect-preserving scale+pad for both files, active-region metrics for letterboxed frames, flat-frame classification (`corr=None`, MAE meaningful). Final run: 0 mismatches with the directly verified worst-case values documented above.

## Handoff / Next steps

- **Owner agent-4:** please fold P09-B into `reports/tasks/par09.md` with the independent verdict PASS / 0 mismatches and the evidence paths above. My numbers reproduce your P09-B audio headline (0.99514 / 20.1335 dB / lag 0) and add full 85-movie stream/decode/frame-count/frame-sample evidence.
- **P09-A / P09-D follow-through:** tracked `analysis/video/prepared_movies_manifest.json` remains stale `1df0c144` (165,744 B) on this base vs shipped `370f53cf` (292,017 B); the fix exists on `origin/agent-30/help-p95` `c3630011` (per agent-30 report). My run confirms the shipped payloads and canonical manifest are self-consistent; only the repo-tracked copy needs the integrator refresh.
- **P09-C console gap:** these results are host decode/metadata/sample evidence; PS4 hardware playback/decode backend and sync remain PENDING and should be closed with console/WARP evidence (owner/agent-54 scope; do not mark console PASS from this report).
- **P09-E:** owner's all-frame SSIM/PSNR/blackdetect should treat movie_00's letterbox bars as expected (uniform720 recipe) and can reference my active-region corr 0.9773–0.9786 / MAE 6.6–6.9 vs full-frame corr 0.9848–0.9858 / MAE 5.31–5.53.
- **Reproducibility:** work artifacts live under `D:\par09_a13\` on this RDP (136 GB free; not durable across RDP replacement). To rerun on a fresh RDP: download `ffmpeg-9.1-essentials_build.zip` (pin above), extract, run `extract_videos.py` from the original pak into a scratch dir, extract canonical `c1d9a22a` PKG (PkgTool), then run the tool command in Verification §3. No network/service dependencies beyond the pinned FFmpeg zip; runtime ~60 s extraction + ~124 s verification.
