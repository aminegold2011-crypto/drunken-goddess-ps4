# par09 — Original-vs-port parity: movies, video manifest & playback

Owner: **agent-4** (branch `agent-4/par09`). Task: `par09` in `docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md` (rows P09-A..E).
All evidence below comes from the original Windows UE 5.8 shipping build/media in `C:\dgps4-cache\original`
and the current candidate artifacts; no original media or binaries are committed. PS4 console evidence
remains **PENDING** (no PS4 hardware was available); host evidence is labelled separately.

## Summary

| Row | Scope | Verdict | Evidence |
|---|---|---|---|
| **P09-A** | Regenerate/verify uniform720 manifest (85/85, pack_digest `a670e088`) vs original media inventory | **PASS** — 33/33 checks; one tracked-tree **MISMATCH** (P09-A-M1 stale in-tree manifest) | `reports/evidence/par09/par09_row_a.json` |
| **P09-B** | Media metadata/streams/durations/codecs + decoded audio samples, original vs prepared | **PASS** — 18/18 checks | `reports/evidence/par09/par09_row_b.json` |
| **P09-C** | Playback/decode/sync vs original media metadata/audio; PS4 decode backend audit | **BLOCKED** for PS4 playback on the canonical package; host playback **PASS** 18/18; canonical PS4 ELF/eboot has OpenH264 OFF / FFmpeg OFF (PS4 movie decode **BLOCKED/MISMATCH**); PS4 console **PENDING**; backend audit **PASS** 6/6 | `reports/evidence/par09/par09_row_c.json`, `reports/evidence/par09/par09_ps4_backend.json` |
| **P09-D** | Staging/PKG freshness + stale-manifest negative control | **PASS** — 17/17 checks; tracked-tree stale MISMATCH (P09-D-M1); cand961 PKG binary unavailable locally (metadata pin only, P09-D-M2) | `reports/evidence/par09/par09_row_d.json` |
| **P09-E** | Sampled (up to 5/movie) + all-frame SSIM/PSNR + blackdetect visual comparison original vs port | **PASS** — 10/10 checks | `reports/evidence/par09/par09_row_e.json` |

Pins used for this report (all measured locally on agent-4 RDP unless marked metadata-only):

- Branch base: `origin/main` `b2ebf335`; at verification time `origin/main` had advanced to `b4908bf5`
  (tracked manifest still stale `1df0c144…`, see M1). Candidate source pin: `origin/agent-2/p95` @
  `2c594d42` (head `a520f1f1`; `git diff --name-only 2c594d42 a520f1f1 -- src tests/host_av` is empty —
  only `tests/ps4/test_p30_release_verifier.py` and `tools/ps4/release_gate/verify_p30_release.py` changed
  under `tests`/`tools/ps4`).
- Canonical candidate PKG `c1d9a22a…` (2,784,952,320 B), extract `work\p93_a4\canon_extract\uroot`
  (422 files, 2,762,823,233 B) and fresh extract `work\par09\pkg_fresh\uroot`; canonical ELF `a1b86d9f…`
  (8,561,560 B), eboot `38ff5b9e…` (6,904,240 B).
- Original media: 85 `.mp4` carved from original pak `5ce71aed…` (592,471,391 B) = 484,012,981 B,
  354.18329 s; committed manifest `analysis/video/extracted_manifest.json` sha `5a3c8e2b…`.
- Tools: Python 3.12.10 (+ numpy 2.6.0); FFmpeg/FFprobe 9.1 essentials (`ffmpeg.exe` sha `ed8f66cb…`,
  `ffprobe.exe` sha `df0199f6…`, zip sha `b9bbbb3a…`); PkgTool.Core.exe (LibOrbisPkg 0.2.231.0);
  host CLI `work\p93_a4\build_merged\bin\dg_host_av_cli.exe` 1,946,580 B sha
  `e3dad29dc8c1cbaddeecc7f32286aca53e80918449c6fa061af15b0b22f41247`; host tests
  `work\par09\host_av_tests_build\dg_host_av_tests.exe` 1,891,080 B sha
  `55615f71bc53b303cfb48a2af3793c51832519033e0472a536855b49084eaa86`.

## Findings

### P09-A — uniform720 manifest and original inventory (PASS; tracked-tree MISMATCH M1)

- Original inventory: 85 videos, 484,012,981 B, 354.18329 s; resolutions `{1320x600:1, 1920x1080:18,
  2560x1440:66}`, profiles `{High@L4.2:17, Main@L3.1:1, Main@L4.2:1, Main@L5.0:66}`, fps `{24:75, 30:10}`,
  audio `{AAC-LC 48 kHz stereo:84, none:1}` (index 51 `T_FAM_RULE_CUTIN.mp4` video-only). Fresh carving from
  the original pak matches the committed extracted manifest 85/85 (0 diffs).
- Shipped/canonical manifest (`movies/prepared_movies_manifest.json` and `assets/prepared_movies_manifest.json`
  in the canonical PKG extract; identical): 292,017 B, sha256
  `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`, policy `uniform720`, 85 videos,
  actions `{transcode:85}`, `escalated=0`, input 484,012,981 B, output 118,386,369 B, `pack_digest_sha256`
  `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa` (recomputed from records = recorded).
  All 85 `/app0/movies` payloads exist, sha256+bytes match the manifest (total 118,386,369 B), faststart
  (moov before mdat) 85/85.
- Independent regeneration with `tools/ps4/prepare_movies.py --policy uniform720` from the freshly carved
  originals (pinned FFmpeg 9.1): 85/85 passed, 0 failed, output 118,386,369 B, all 1280x720 High@L4.0,
  `pack_digest` `a670e088…`, wall 129.739 s; raw regen manifest 180,489 B sha `d7d4ddff…`. All 85 per-video
  records are identical to the shipped manifest and all 85 payloads are **byte-identical** to the shipped
  payloads. Differences vs shipped are run-metadata only: `generated_utc`, `summary.wall_seconds`,
  `output.out_dir`, `recipe.regenerated_from`, `recipe.uniform720_escalated_contract`, `summary.escalated`
  (raw script 19 policy-mandated overrides vs shipped normalized 0) — P09-A-M2, no content defect.
- Helper agent-30's canonical generator (`gen_uniform720_manifest.py` sha `dc8ee9de…`) run on **our**
  regenerated payloads produced 292,016 B `d75f3d5e…` differing from the shipped manifest only at
  `/generated_utc` and `/summary/wall_seconds`; pinning those two run-metadata fields to the shipped values
  reproduces **292,017 B sha `370f53cf…` byte-for-byte** (verified locally, `par09_helper_verification.json`).
- Bundle-v2 `SHA256SUMS` (from `origin/agent-30/help-p95`) has 96 entries / 85 loose `video/movie_XX.mp4`
  entries, all 85/85 matching the candidate manifest outputs; `manifest.json` sha `e74af7a2…`. Tracked
  fragment `analysis/video/video_fragment_uniform720.json` (`326d39c7…`) has 85 entries whose
  sha256/raw_size match the outputs 85/85.
- **P09-A-M1:** the tracked `analysis/video/prepared_movies_manifest.json` on `origin/main` (still at
  `b4908bf5`) and `origin/agent-2/p95` (`a520f1f1`) is the stale action-policy manifest: 165,744 B sha
  `1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab`, policy `action`, 18 copy + 1 remux +
  66 transcode, 376,766,973 B, pack_digest `0ad3fad8…`. The fix already exists on
  `origin/agent-30/help-p95` (`c3630011`): 292,017 B `370f53cf…`.

### P09-B — metadata/streams/decoded audio (PASS 18/18)

- 85 originals and 85 prepared payloads probed without error; both sides decode cleanly. Prepared is
  uniformly 1280x720 H.264 High@L4.0 yuv420p (intentional uniform720 transcode of originals at
  1320x600/1920x1080/2560x1440, Main/High profiles).
- Video: codec h264 both all, fps identical all, `nb_frames` identical all, duration delta max **0.0420 ms**
  (index 51) ≤ 1 ms; audio: stream presence matches (84 tracks, video-only index 51), both AAC-LC 48 kHz
  stereo, audio duration delta 0.0 ms, decoded sample-count delta max **0** samples.
- Decoded audio finding: **81 of 84 original AAC tracks decode to digital silence** (all-zero PCM) despite
  declared bitrates; prepared preserves all 81 silent tracks bit-identically (zero PCM, sha equal). Only
  movies **68/69/70** (`T_PRERENDER_OP_EN/JP/SC`) are audible: original RMS 13461.959 vs prepared RMS
  13385.189, lag **0 samples**, correlation **0.997539**, SNR **23.082 dB** (all three), compared length
  1,946,000 samples. Example index 68 PCM sha256: original `4a828b2f…`, prepared `47bc16eb…` (lossy AAC
  128 kb/s re-encode, expected).

### P09-C — playback/decode/sync + PS4 decode backend (host PASS 18/18; PS4 canonical BLOCKED)

- Host player `dg_host_av_cli.exe movie <i> --cache … --repo … --app0-root … --no-cue --no-pack-sha
  --ffmpeg … --ffprobe … --max-seconds 60 --wav …` executed for all **85** canonical `/app0` movies:
  `verdict=BLOCKED host=PASS checks=18/18 movies=85 presented=8726 audio_rendered=17011200 elapsed=73.78s`
  (`par09_row_c.json`, wall 73.76 s).
  - All 85 rc=0, `play_ok=1`, `ended=1`, final state `Ended`; 85/85 play all frames on the 60 Hz host
    clock: total steps 21,264 = Σ ceil(frames×60/fps); preload frame 0 then present `frames-1` frames
    (total 8,726); capture uploads = frames, last captured index = frames-1, 0 upload failures / 0 repeated
    uploads; reported 1280x720 and fps matches original (24 fps ×75, 30 fps ×10 = indices 2–9, 83, 84).
  - Timing: manifest duration vs original max delta 0.042 ms; final video position/duration max delta
    0.042 ms; presentation/audio seconds match 60 Hz tick granularity (max overshoot 8.334 ms); max
    absolute drift 0.000000 s, max residual 0.000000 s, 0 hard resyncs, 0 stall fallbacks.
  - Audio clock: 84 audio movies are audio-master (`audio_driven_clock_updates == video_audio_driven_updates
    == steps`, 0 platform fallback, 0 wall-driven); video-only index 51 uses wall-clock fallback
    (`steps=105`, `platform_fallback_updates=105`, `video_wall_driven_updates=105`, 0 audio-driven);
    `movie_has_audio_track`/manifest audio flags match original; decoded audio frames == original decoded
    samples for every movie, `movie_audio_trim_frames=0`.
  - Rendered audio: `audio_blocks == steps`, `audio_frames_rendered == steps×800` (48 kHz) = 17,011,200 total,
    WAV frames/sample rate match (48 kHz stereo). Captured WAV vs original decoded PCM: video-only index 51
    and 81 silent originals are all-zero WAV; audible 68/69/70 have lag 0, correlation 0.997539, SNR
    23.082 dB, gain_ratio 0.996396, compared 1,946,000 samples; peak movie/mixed 1.000000 with 0 clipped
    output samples.
  - Last captured frame vs original last frame (original decoded with the same scale+pad recipe): max
    absolute mean-luma delta **0.00224**; black last frames match original indices `[5,6,68,69,70]`.
  - Host A/V unit tests (`dg_host_av_tests.exe`, same pinned source): complete PKG-derived real cache staged
    **326 checks / 0 failures** (`host_av_tests_fullcache_fresh.log` sha `b762ab60…`); no-cache synthetic-only
    **143 checks / 0 failures + 2 SKIP** (`host_av_tests_nocache_rerun.log` sha `624b3d57…`); an earlier
    partial-cache negative run with only 6 of 10 packs (missing audio_bgm/audio_voice/misc/textures) failed
    **326 / 18** with audio cue/voice `AssetUnavailable` (`host_av_tests_fullcache_rerun.log` sha
    `73460d18…`) — explained environmental negative, not a content regression.
- PS4 backend audit (`par09_ps4_backend.json`, PASS 6/6, 6,904,240 B canonical eboot, 8,561,560 B canonical ELF):
  - Canonical PKG `c1d9a22a…` / ELF `a1b86d9f…` / eboot `38ff5b9e…`: **no compiled software decoder**
    (`decoder=None`, `CWelsDecoder=0`, `ps4-openh264-software-decode=0`, `ps4-ffmpeg-software-decode=0`;
    hardware sceVideodec2/sceAvPlayer paths disabled in this tree). Manifest path refs = 6 in ELF/eboot.
    **PS4 movie decode on canonical c1d9a22a is BLOCKED/MISMATCH** (host playback evidence does not
    transfer to this ELF).
  - OpenH264-ON successor `cand961` (ELF `881542f9…` 9,092,056 B, eboot `18424a6a…` 7,382,464 B): decoder
    `openh264` compiled in (ELF `CWelsDecoder=45`, `ps4-openh264-software-decode=1`; eboot 13 / 1; manifest
    refs 6). Its PKG binary is **not staged locally**; PKG `961a4c82…` is a metadata pin from
    `SHA256SUMS.txt` only (P09-D-M2). PS4 console playback of cand961 remains **PENDING**.
  - The helper-p95 successor `284a21a2…` is a **different** package build from `cand961`: same ELF
    `881542f9…`, PKG sha `284a21a2…` (2,785,411,072 B), eboot `d2c4e5d8…` (7,382,448 B) built from
    agent-30 path vs cand961's agent-45 path (`p93_a19_oh264_pkg`) with PKG `961a4c82…` and eboot
    `18424a6a…`. Do not conflate them; neither PKG binary was available for hashing.

### P09-D — staging/PKG freshness and stale-manifest negative control (PASS 17/17)

- Canonical staging (`work\p93_a4\canon_extract\uroot`): manifest `370f53cf…`, policy `uniform720`, 85
  payloads total 118,386,369 B matching manifest 85/85, `pack_digest` recorded = recomputed `a670e088…`,
  `escalated=0`, `actions={transcode:85}`, `assets/prepared_movies_manifest.json` identical, eboot refs 6.
- Fresh extraction of canonical PKG `c1d9a22a…` with PkgTool (`pkg_extract --verbose`, rc=0, 13.43 s, 422
  files, 2,762,823,233 B) into `work\par09\pkg_fresh\uroot`: stage `stage_ok=True`, manifest `370f53cf…`,
  85/85 payloads match 118,386,369 B, payloads byte-identical to canonical extract, pack_digest `a670e088…`.
- Successor `cand961_extract\uroot` payloads are byte-identical to canonical 85/85 (successor stage
  `370f53cf…`). Artifact pins verified by hash: canonical PKG 2,784,952,320 B `c1d9a22a…`, ELF 8,561,560 B
  `a1b86d9f…`, eboot 6,904,240 B `38ff5b9e…`; cand961 ELF 9,092,056 B `881542f9…`, eboot 7,382,464 B
  `18424a6a…`; cand961 PKG binary exists=False, metadata pin `961a4c82…` recorded (P09-D-M2).
- Negative control: `work\par09\neg_stale_uroot` with the in-tree stale manifest `1df0c144…` (action
  policy, 165,744 B) is **rejected** by the staging validator (`stage_ok=False`, `rejected=True`):
  manifest sha mismatch vs `370f53cf…`, `policy action != uniform720`, `pack_digest 0ad3fad8… != a670e088…`,
  payload sha/byte mismatch `[0,2,3,4,5]`.
- **P09-D-M1:** same tracked-tree staleness as P09-A-M1 (in-tree manifest is stale action policy; a build
  from that tree would stage the wrong manifest). **P09-D-M2:** cand961 PKG binary not staged locally;
  metadata pin only.

### P09-E — sampled + all-frame visual comparison and blackdetect (PASS 10/10)

- All 85 movies compared over every aligned frame: **8,811 frames** (original `nb_frames` == prepared
  `nb_frames` == compared frames for 85/85, 0 missing). Original is scaled/padded with the exact uniform720
  recipe `scale=1280:720:force_original_aspect_ratio=decrease:force_divisible_by=2,pad=1280:720:(ow-iw)/2:(oh-ih)/2:black,format=yuv420p`;
  prepared decoded as-is; FFmpeg `ssim`/`psnr` filters per frame; `blackdetect=d=0.04:pic_th=0.98:pix_th=0.10`
  on both sides.
- Overall SSIM (All): **min 0.93488** at index 4 frame 0; median of per-movie medians **0.99659**;
  minimum per-movie median 0.97332. Overall PSNR avg: **min 33.15 dB** at index 4 frame 148; median of
  per-movie medians **45.625 dB**; minimum per-movie median 37.725 dB. 92 pixel-identical frames across
  movies 35(5), 51(6), 68(12), 69(12), 70(12), 72(2), 74(2), 80(18), 81(23). Frames below SSIM 0.98 = 1,867,
  below 0.95 = 13, below PSNR 35 dB = 26, below 30 dB = 0.
- Worst frames: SSIM — idx 4 f0 0.93488; 68/69/70 f644 0.94370/0.94413/0.94533; 84 f81 0.95790; 83 f150
  0.96183; 13 f143 0.96846; 10 f1 0.97466. PSNR — idx 4 f148 33.15 dB; 69/68/70 f741 34.41/34.42/34.44 dB;
  84 f102 34.82 dB; 13 f143 35.77 dB; 83 f71 36.49 dB. These are lossy x264 CRF23 vs high-bitrate original
  re-encodes, not missing/wrong content (worst-case values stay above the 0.80 SSIM / 20.0 dB PSNR
  mismatch floors; per-movie medians above 0.94 / 35.0 dB).
- Sampled frames: **422** unique quantile samples across 85 movies (up to 5/movie: 0/25/50/75/100% of
  aligned frames); movie 29 (`T_FAM_STANDBY_A_TYPEA_CLOSE.mp4`) has only 2 frames, both sampled (expected
  total 422 = 83×5 + 2×5 + 2). Sampled min SSIM 0.93488, sampled min PSNR 34.730 dB; 0 sampled frames below
  mismatch floors.
- Black frames: 11 movies have matching black segments — 1, 3, 4, 5, 6, 8, 9, 68, 69, 70, 72; total black
  seconds prepared **6.6 s** vs original **6.567 s** (per-frame boundary rounding; all segments overlap
  within tolerance). 0 prepared-black-not-original, 0 original-black-not-prepared; mismatch lists
  `low_ssim_frames`, `low_psnr_frames`, `prepared_black_not_original`, `original_black_not_prepared` all
  empty (counts 0).

### Independent helper verification

- **agent-30 (P09-A)**: branch `origin/agent-30/help-par09` @ `336a36d2`, report
  `reports/helpers/par09-agent-30.md` (sha `cea4e30a…`), evidence `reports/evidence/par09/agent30/p09a_evidence.json`.
  Claimed P09-A PASS (85/85 regen, pack_digest `a670e088`, canonical generator pinned to `370f53cf`,
  bundle-v2/fragment/canonical extract 85/85) plus stale-tree MISMATCH. Owner independently re-ran their
  canonical generator (`dc8ee9de…`) on owner-regenerated payloads: only `generated_utc` + `summary.wall_seconds`
  differed, pinned output 292,017 B `370f53cf…` == candidate byte-for-byte; bundle-v2 85/85 and fragment
  85/85 confirmed; their raw generator manifest hash (`cc7e7140…`/`d6b64939…`) differs from owner's raw
  manifest only by serialization/run metadata; all 85 video records equal. Confirmed.
- **agent-28 (P09-D)**: branch `origin/agent-28/help-par09` @ `c55c6ab5`, report
  `reports/helpers/par09-agent-28.md` (sha `0fa406e2…`), evidence
  `reports/evidence/par09/agent28/`. Claims: independent PkgTool validate 28 OK/0 FAIL + extract 422
  files/2,762,823,233 B; 9/9 positive checks PASS; 22/22 controls detected (stale `1df0c144…` rejected in
  all-copies and each single-copy variant, 1-bit payload tamper, manifest tamper, bundle tamper, missing/
  extra payload); source-tree canary preserved; `build_movie_pack.py --verify-only` fails on the shipped
  staged layout; tracked manifest stale on main/p95; successor `284a21a2…` PKG inaccessible. Owner verified
  the evidence JSON summaries (PASS 9/9, controls 22/22, canary True), reproduced the `build_movie_pack.py`
  failure locally (rc=1, `ERROR: unexpected files in …\uroot\movies: ['prepared_movies_manifest.json']`),
  checked `origin/main`/`origin/agent-2/p95` stale `1df0c144…` vs `origin/agent-30/help-p95` `370f53cf…`,
  and re-ran the stale-manifest rejection with our validator (see P09-D). Confirmed. The eboot discrepancy
  the helper flagged is resolved: `cand961` (agent-45 build, eboot `18424a6a…`, PKG pin `961a4c82…`) and
  helper successor `284a21a2…` (agent-30 build, eboot `d2c4e5d8…`) are two distinct builds sharing ELF
  `881542f9…`.
- P09-B independent helpers **agent-13** and **agent-54** announced in thread `par09` at 03:19:42Z /
  03:21:03Z that they are taking P09-B. At report time no `agent-13/help-par09` or `agent-54/help-par09`
  branch existed on origin; their reports are not cited here and P09-B remains covered by owner evidence
  above.

### Consolidated mismatch / blocker list

| ID | Severity | Finding | Evidence | Fix / owner |
|---|---|---|---|---|
| P09-A-M1 / P09-D-M1 | tracked-tree staleness | `analysis/video/prepared_movies_manifest.json` on `origin/main` (`b4908bf5`) and `origin/agent-2/p95` (`a520f1f1`) is stale action policy `1df0c144…` (165,744 B, 376,766,973 B, pack `0ad3fad8…`) vs shipped `370f53cf…` (292,017 B, 118,386,369 B, pack `a670e088…`) | `par09_row_a.json`, `par09_row_d.json`, `par09_helper_verification.json` | Integrator: land `370f53cf…` manifest from `origin/agent-30/help-p95` `c3630011` (and `.gitattributes -text` for CRLF byte-exactness); then re-validate staged tree |
| P09-A-M2 | run-metadata only | Fresh `prepare_movies.py` uniform720 run differs from shipped manifest only in `generated_utc`, `summary.wall_seconds`, `output.out_dir`, `recipe.regenerated_from`, `recipe.uniform720_escalated_contract`, `summary.escalated=19 vs 0`; 85 records + payloads + pack_digest identical | `par09_row_a.json`; `par09_helper_verification.json` | No content fix; canonical generator pinned reproduces `370f53cf…` byte-exact; document normalized `escalated=0` if regenerating manifest |
| P09-C-M1 | **blocker (PS4 playback)** | Canonical PKG `c1d9a22a…`: ELF `a1b86d9f…` / eboot `38ff5b9e…` have OpenH264 OFF (`CWelsDecoder=0`, 0 OpenH264 backend, FFmpeg hook 0) and hardware decode disabled → PS4 movie decode BLOCKED/MISMATCH; console PENDING. Host playback PASS 18/18 | `par09_ps4_backend.json`, `par09_row_c.json` | Release owners: ship OpenH264-ON build (cand961/successor) and verify movie playback on PS4 hardware; do not claim canonical c1d9a22a PS4 movie playback |
| P09-D-M2 | candidate binary unavailable | cand961 PKG `961a4c82…` (2,785,411,072 B) and p95 successor PKG `284a21a2…` (2,785,411,072 B) binaries not staged locally/accessible; only metadata/SHA256SUMS pins and ELF/eboot bytes verified; PKG sha/validate/extract PENDING | `par09_row_d.json`, `par09_helper_verification.json` | Provide successor PKG binary; run `pkg_validate`/`pkg_extract` + `par09_audit.py row-d` + backend scan |
| P09-D-M3 (helper agent-28 M2) | tool vs shipped layout | `tools/ps4/build_movie_pack.py --verify-only` on canonical staged `uroot` exits 1: `ERROR: unexpected files in …\uroot\movies: ['prepared_movies_manifest.json']` (tool assumes `movies/` has only mp4, while PKG stages manifest there and runtime reads `/app0/movies/prepared_movies_manifest.json`) | reproduced locally, `par09_helper_verification.json`; helper `reports/evidence/par09/agent28/build_movie_pack_verify_staged.log.txt` | Tool owner: allow/require staged manifest in `movies/` or scope layout check to pre-staging output |
| Successor identity | note | `cand961` = agent-45 build (`p93_a19_oh264_pkg`), PKG `961a4c82…`, eboot `18424a6a…` 7,382,464 B; p95 helper successor = agent-30 build, PKG `284a21a2…`, eboot `d2c4e5d8…` 7,382,448 B; both share ELF `881542f9…` | `par09_helper_verification.json`, helper builds | Use full (pkG, ELF, eboot) pins, never short "successor" label |

## Changes

- Added `tools/ps4/par09/par09_audit.py` — original-vs-port audit for P09-A (manifest/original inventory),
  P09-B (metadata/streams/decoded PCM), P09-D (PKG staging, pins, stale-manifest negative control).
- Added `tools/ps4/par09/par09_ps4_backend.py` — binary decoder/backend audit of canonical and cand961
  PKG/ELF/eboot (OpenH264/FFmpeg signatures, manifest references, console-status caveats).
- Added `tools/ps4/par09/par09_playback.py` — host playback of all 85 movies via `dg_host_av_cli.exe`,
  18 timing/frame/audio/black-frame checks, WAV capture vs decoded original PCM, host unit-test log
  summariser and PS4 backend cross-reference.
- Added `tools/ps4/par09/par09_frames.py` — all-frame + sampled SSIM/PSNR comparison and blackdetect on
  original (scaled/padded) vs prepared payloads for all 85 movies.
- Added `tools/ps4/par09/par09_verify_helpers.py` — local cross-verification of helper claims (canonical
  generator pin, bundle-v2/fragment, agent-28 evidence, layout negative reproduction, successor eboot pins).
- Added machine-readable evidence under `reports/evidence/par09/`:
  `par09_row_a.json` (14,448 B), `par09_row_b.json` (208,127 B), `par09_row_c.json` (525,443 B),
  `par09_row_d.json` (11,375 B), `par09_row_e.json` (289,852 B), `par09_ps4_backend.json` (9,077 B),
  `par09_helper_verification.json` (9,677 B).
- Added this report `reports/tasks/par09.md`. No original game media, binaries, PKG extracts or secrets are
  committed; large artifacts remain in `C:\dgps4-cache` / `C:\dgps4-a4\work`.

## Verification

Environment: Python 3.12.10 with numpy 2.6.0; FFmpeg/FFprobe 9.1 essentials at
`C:\tools\ffmpeg\ffmpeg-9.1-essentials_build\bin` (`ffmpeg.exe` sha `ed8f66cb…`, `ffprobe.exe` sha
`df0199f6…`, zip sha `b9bbbb3acece000cbeec994f856649354e52c773807841e78908374b24d658fd`); PkgTool.Core.exe
(LibOrbisPkg 0.2.231.0, `DOTNET_ROLL_FORWARD=LatestMajor`); original cache via `python bin\ps4-fetch.py
ensure` (107 files; original pak 592,471,391 B sha `5ce71aed…`).

Commands run from `C:\dgps4-a4\repo` (host paths on agent-4 RDP):

```powershell
# P09-A / P09-B / P09-D evidence
python tools\ps4\par09\par09_audit.py row-a --out-dir reports\evidence\par09
python tools\ps4\par09\par09_audit.py row-b --candidate-uroot C:\dgps4-a4\work\p93_a4\canon_extract\uroot --jobs 4 --out-dir reports\evidence\par09
python tools\ps4\par09\par09_audit.py row-d --out-dir reports\evidence\par09

# P09-C PS4 backend + host playback (all 85)
python tools\ps4\par09\par09_ps4_backend.py --out reports\evidence\par09\par09_ps4_backend.json
python tools\ps4\par09\par09_playback.py --candidate-uroot C:\dgps4-a4\work\par09\host_av_cache_full\app0 `
  --cache C:\dgps4-a4\work\par09\host_av_cache_full --repo-shim C:\dgps4-a4\work\par09\repo_shim `
  --out reports\evidence\par09\par09_row_c.json --jobs 4 --max-seconds 60 --wav-dir C:\dgps4-a4\work\par09\wav

# P09-E all-frame + sampled comparison
python tools\ps4\par09\par09_frames.py --out reports\evidence\par09\par09_row_e.json --jobs 4 `
  --log-dir C:\dgps4-a4\work\par09\frames_logs

# helper-claim cross-checks
python tools\ps4\par09\par09_verify_helpers.py
```

Observed results (stdout / evidence JSON):

- P09-A: `PASS 33/33`, regeneration 85/85, `pack_digest` `a670e088…`; P09-B: `PASS 18/18
  decode_clean=True audio_snr=[23.082,23.082,23.082] corr_min=0.997539 lag=[0] silent=81 audible=[68,69,70]
  max_vdur_delta_ms=0.0420`; P09-D: `PASS 17/17` (fresh extract stage ok, stale tree rejected).
- P09-C: `P09-C verdict=BLOCKED host=PASS checks=18/18 movies=85 presented=8726 audio_rendered=17011200
  elapsed=73.78s`; backend: `PASS 6/6` (`canonical_elf` decoder None Wels 0; `cand961_elf` decoder
  openh264 Wels 45; both ffmpeg hook 0).
- P09-E: `P09-E verdict=PASS checks=10/10 movies=85 frames=8811 ssim_min=0.93488 psnr_min=33.150
  elapsed=83.69s`.
- Helper verification: canonical generator diff paths `['/generated_utc', '/summary/wall_seconds']`,
  pinned bytes == candidate True (sha `370f53cf…`); bundle-v2 85/85; fragment 85/85; agent-28 9/9 PASS,
  22/22 controls, canary True; layout reproduction rc=1; refs `origin/main`/`agent-2/p95` manifest
  `1df0c144…` vs `agent-30/help-p95` `370f53cf…`; stale-tree negative control rejected; successor ELF sha
  equal True / eboot differ True.
- Fresh canonical PKG extraction: `PkgTool.Core.exe pkg_extract --verbose …` rc=0, 13.43 s, 422 files,
  2,762,823,233 B (`work\par09\pkg_fresh_extract.log`). Host unit-test logs: full cache `checks=326
  failures=0`; no-cache `checks=143 failures=0` + 2 SKIP; partial cache negative `checks=326 failures=18`
  (missing 4 packs, explained).

Evidence file hashes (sha256):

| File | Bytes | sha256 |
|---|---|---|
| `reports/evidence/par09/par09_row_a.json` | 14,448 | `1421978baec519266e421d30ad59a2e3fccabdc2091a176a72a9296a1079c2d9` |
| `reports/evidence/par09/par09_row_b.json` | 208,127 | `26798cab832535d24b3badf2f44e04ad568403d7d63adf6631f6563452f7cfd0` |
| `reports/evidence/par09/par09_row_c.json` | 525,443 | `e2193653d32776841515596b5bf571252bcafcdde279683560932ab68e6838e5` |
| `reports/evidence/par09/par09_row_d.json` | 11,375 | `2ccc003ec84f7f2f7f008e82dc3c88516c92db42423b5dee6f7645f060bd3717` |
| `reports/evidence/par09/par09_row_e.json` | 289,852 | `667080945299522994d01a7f68803fe9fc494348547868af502c9337ee1e6b2e` |
| `reports/evidence/par09/par09_ps4_backend.json` | 9,077 | `81a44bdf63e1ca3827fa3acb2330b39912fdc24aa46307d4d73d205828d850a4` |
| `reports/evidence/par09/par09_helper_verification.json` | 9,677 | `301b7838fcc111ff5eabb90c44518bdee8b5a6e566da5b09e36e99974ff8e8b6` |

## Handoff / Next steps

1. **Integrator:** refresh tracked `analysis/video/prepared_movies_manifest.json` to
   `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f` (292,017 B, available on
   `origin/agent-30/help-p95` `c3630011`; preserve CRLF via `.gitattributes -text`) so main/p95 trees no
   longer stage stale action-policy manifest `1df0c144…`; then re-run `par09_audit.py row-a row-d`.
2. **Tool owner:** fix `tools/ps4/build_movie_pack.py` layout validation for staged `movies/` containing
   `prepared_movies_manifest.json` (reproduced rc=1), or scope `--verify-only` to pre-staging output.
3. **Release owners (a2/a51/p95/p93):** canonical PKG `c1d9a22a…` is **not PS4-playable for movies**
   (OpenH264 OFF / FFmpeg OFF / hardware paths disabled). Release must use an OpenH264-ON build
   (`cand961` ELF `881542f9…` / eboot `18424a6a…`, or the separate `284a21a2…` build with eboot
   `d2c4e5d8…`), and PS4 movie playback must be verified on real hardware before claiming P09-C console
   PASS (currently **PENDING**).
4. **Successor PKG audit:** when the cand961 or 284a21a2 PKG binary is staged, hash it against its
   `SHA256SUMS` pin (`961a4c82…` / `284a21a2…`), run `pkg_validate`/`pkg_extract`, then re-run
   `par09_audit.py row-d` with `--successor-pkg` and `par09_ps4_backend.py` with `--cand961-pkg`
   (currently metadata-pin-only, P09-D-M2).
5. **P09-B follow-up:** agent-13 and agent-54 announced independent P09-B verification after owner work;
   if their branches/reports land, cross-check and append their evidence hashes to the helper section
   without replacing owner evidence. P09-A..E themselves are covered with truthful results; the only
   open release-affecting items are M1 (manifest), M2 layout, and P09-C PS4 decode/console verification.
