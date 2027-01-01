# par09 — P09-B helper: original-vs-port movie metadata, streams, durations and decoded samples (agent-54)

## Summary

**Verdict: P09-B PASS on the canonical shipped port payloads — 0 mismatches across all checks.**
One real finding outside the payload itself: uniform720 regeneration is **not byte-deterministic across Windows OS builds** (Server 2025 vs Server 2022 changes the AAC encoder output for the 3 audible OP movies by +1 byte each). The shipped/canonical payloads are the Server-2022 bytes and pass; regen-provenance claims must pin the OS build.

Independent reproduction of row P09-B ("compare movie files, audio streams, durations, codecs and decoded samples against original media; list diffs") on the 85 original movies vs the 85 uniform720 port payloads of the candidate PKG `c1d9a22a…` (shipped manifest `370f53cf…`, `pack_digest_sha256 = a670e088…`).

- Branch `agent-54/help-par09` based on `origin/main` `b4908bf5`; row claimed in `#par09` 03:21Z; no overlap with P09-A (agent-30) or P09-D (agent-28).
- **Original inventory (fresh carve):** 85/85 movies, **484,012,981 B**, fresh manifest `original_extracted_manifest.json` sha256 `8137ec65…`; semantically identical to committed `analysis/video/extracted_manifest.json` (`5a3c8e2b…`) apart from `generated_utc` / output path fields.
- **Port payloads (canonical shipped bytes):** 85/85 files, **118,386,369 B** = shipped `output_bytes`; every file's on-disk sha256+size equals the shipped manifest `output.sha256`/`bytes`; recomputed pack digest from disk = **`a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`** = declared pack digest.
- **Metadata / streams:** 0 mismatches / 85 movies. fps 85/85 equal, nb_frames 85/85 equal, audio presence 85/85 equal; video/container duration delta max **0.042 ms**, audio duration delta **0**; only expected uniform720 recipe changes (1280x720 High@L4.0 yuv420p; audio bitrate tag 128k target); 0 unexpected differences among 12 video + 7 audio descriptor classes (codec tags, SAR/DAR, field order, color tags, channel layout all preserved).
- **Decoded audio (owner claim independently reproduced on shipped bytes):** 84/85 movies carry audio; **81/84 tracks are digitally silent** (all-zero s16le PCM) and **all 81 are preserved exact-zero**; the only 3 audible movies are the OP videos **movie_68/69/70 = T_PRERENDER_OP_EN/JP/SC.mp4** (all three carry the same 40.5417 s stereo track). Stereo-interleaved lag-0 **corr = 0.995140**, **SNR = 20.133 dB**, best lag **0 samples (0.0 ms)** — matches the owner's `corr 0.99514 / SNR 20.13 dB / lag 0`. 0 mismatches.
- **Decoded video:** 5 deterministic sampled frames per movie = **425 frame pairs**; 8x8 block luma **SSIM min 0.943312 / mean 0.994987**, **PSNR-Y min 32.256 dB / mean 45.977 dB**; **0 black-frame regressions**; movie_00 (1320x600) pad geometry passes (69-row pads mean Y 16.0–16.03, max row 16.535; SSIM 0.9932–0.9947 vs correct scale+pad reference vs 0.5331–0.5436 vs wrong direct-stretch). 0 mismatches.
- **Port envelope:** 85/85 `1280x720 High@L4.0 yuv420p`; faststart 85/85; no `ctts` 85/85; `has_b_frames=0` 85/85; audio AAC-LC 48 kHz stereo 84 + none 1 (`movie_51`); `ftyp,moov,free,mdat` box order 85/85.
- **Determinism finding:** re-running the in-tree `tools/ps4/prepare_movies.py --policy uniform720` from the same originals + same pinned FFmpeg 9.1 on Windows Server 2025 (10.0.26100) gives 82/85 byte-identical outputs and **+1 byte each on movies 68/69/70** (AAC `soun` samples only; 992/1902 sample sizes differ, video 973/973 sample sizes identical and video payload identical), pack_digest `d4e39369…` / 118,386,372 B instead of shipped `a670e088…` / 118,386,369 B. Server 2022 (10.0.20348) Intel (a30) and AMD (a28) hosts both reproduce the shipped bytes. Evidence: `reports/evidence/par09/agent54/regen_determinism.json`.
- **Stale tracked manifest corroborated (pre-existing, not P09-B):** `analysis/video/prepared_movies_manifest.json` on main sha256 `1df0c144…` (165,744 B) is not the shipped `370f53cf…` (292,017 B); already flagged by a30/a28, fix commit `4b760064` on `origin/agent-30/help-p95`. P09-A covers it; not duplicated here.

## Findings

### 1. Payload identity and manifest integrity (0 mismatches)

`checks.original_payload_identity`:

- 85 originals, 484,012,981 B, 0 mismatches.
- Each fresh original sha256+bytes equals (a) the fresh extraction manifest record, (b) committed `analysis/video/extracted_manifest.json` (`5a3c8e2bcfc87cea16d02f59fcb49260259365f12ca03a1c0518b3669f0f7a9b`), and (c) the shipped manifest `input.sha256/bytes`.

`checks.prepared_payload_identity` (`--port-payload-source canonical`):

- 85 port payloads, 118,386,369 B = shipped manifest `summary.output_bytes`.
- Every on-disk sha256+size equals the shipped manifest `output.sha256/bytes` -> 0 mismatches.
- Pack digest recomputed from shipped records = recomputed from on-disk hashes = declared `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`; `pack_digest_ok = true`.
- `raw_regen_output_diff_count = 3` records (not counted as canonical mismatches) that my Server-2025 regen manifest outputs for movies 68/69/70 differ from the canonical disk hashes — this is the determinism finding, section 6.
- `checks.raw_regen_inputs_vs_fresh_originals`: 0 mismatches (my regen manifest input sha256/bytes = fresh originals for all 85).

Canonical bytes provenance: the verifier only accepts bytes whose per-file sha256 equals the shipped manifest record, so the local `canonical_port/movies` dir (82 files whose sha256 matched the shipped manifest, built from my regen outputs, + the 3 canonical OP files copied from agent-28's canonical PKG `c1d9a22a` extract) is byte-identical to the shipped payload set — confirmed by the 85/85 hash match, byte total and pack digest.

### 2. Original movie metadata distributions (85 movies)

`checks.metadata_streams.distributions_original`:

- Resolution: `1320x600`: 1 (`movie_00` T_EVENT_010_090.mp4), `1920x1080`: 18, `2560x1440`: 66.
- Video profile/level: High@L4.2: 17, Main@L4.2: 1, Main@L3.1: 1, Main@L5.0: 66; codec h264, pix_fmt yuv420p (85/85).
- Frame rate: 24/1: 75, 30/1: 10.
- Audio: AAC-LC 48000 Hz stereo: 84; no audio: 1 (`movie_51` T_FAM_RULE_CUTIN.mp4).
- Container duration sum 354.18329 s; video duration sum 354.18329 s; audio duration sum 352.433332 s (84 tracks; total decoded audio frames 16,916,800 = 352.4333 s).
- Original bitrate ranges: video 1,841,795–17,724,740 bps; audio 266,400–317,240 bps.
- Original container layout: faststart 84/85 (1 non-faststart: top-level `ftyp,uuid,mdat,moov`), `ctts` 1/85, `has_b_frames=1` 1/85; top-level box patterns `ftyp,moov,uuid,free,mdat`: 65, `ftyp,moov,uuid,mdat`: 15, `ftyp,moov,skip,mdat`: 4, non-faststart: 1. (The port normalizes all 85 to faststart, no `ctts`, `has_b_frames=0`.)

### 3. Port metadata, recipe deltas and stream descriptors (0 mismatches)

`checks.metadata_streams.distributions_port`:

- Resolution: `1280x720`: 85; profile/level **High@L4.0**: 85; h264 yuv420p 85/85.
- Frame rate: 24/1: 75, 30/1: 10; `nb_frames` equal 85/85; fps equal 85/85.
- Audio presence equal 85/85; AAC-LC 48000 Hz stereo 84 + none 1 (`movie_51`).
- Duration deltas (port − orig): video min 0.0 / max +0.042 ms; container min 0.0 / max +0.042 ms; audio min/max 0.0 ms. (Thresholds: video/container <= 1 frame period + 0.5 ms; audio <= 150 ms.)
- Output bitrate ranges: video 339,864–10,265,862 bps; audio 2,277–126,537 bps (silent tracks encode ~2.3 kbps; audible OP tracks ~126 kbps).
- `checks.port_output_envelope`: 0 violations; faststart 85/85; no `ctts` 85/85; `has_b_frames=0` 85/85; box order `ftyp,moov,free,mdat` 85/85; exactly 1 video stream + (1 audio stream iff original had audio), 0 other streams.
- `checks.manifest_record_accuracy`: 0 mismatches — shipped manifest input/output records (`width,height,video_codec,profile,level,pix_fmt,fps,nb_frames,has_audio,duration,audio_codec,audio_profile,audio_sample_rate,audio_channels,audio_duration,faststart,has_ctts`) equal live ffprobe of fresh originals and canonical port files for all 85 (durations within 1e-4 s manifest rounding).

Supplementary descriptor probe (`probe_stream_extras.py`, evidence `stream_extras.json`):

- Expected uniform720 recipe differences only: 85/85 video (68 movies `profile,level` High@L4.2/L5.0/Main -> High@L4.0; 17 movies `level` only), 84/84 audio (`bit_rate` tag only). **0 unexpected stream descriptor diffs** across all 85 movies.
- Preserved descriptor distributions (orig == port): video 83x `avc1, yuv420p, progressive, SAR 1:1, DAR 16:9, no color tags`; 1x `avc1, yuv420p, progressive, bt709/tv/bt709/bt709, no SAR/DAR`; 1x `avc1, yuv420p, progressive, DAR 16:9, SAR 1:1, range tv, color_space bt709, other color fields unset`; audio 84x `mp4a, AAC LC, 48000 Hz, stereo, channel_layout stereo` + 1 none.

### 4. Decoded audio samples — owner claim independently reproduced (0 mismatches)

Full decode of every audio track of both sides to s16le stereo PCM (`-map 0:a:0 -vn -sn -f s16le -acodec pcm_s16le -ar 48000 -ac 2`). Metric convention: **primary corr/SNR is on stereo-interleaved flattened L,R PCM at lag 0** (the owner-claim convention); mono-mix values are supplementary; lag searched on the mono mix over ±9600 samples and stereo re-evaluated at best lag.

`checks.audio_decoded_samples`:

- 84 movies with audio, 1 without (`movie_51`).
- Original digitally silent (all samples 0): **81/84**; preserved exact-zero: **81/81**; silent became audible: **0**; preserved near-zero only: 0.
- Sample-count delta 0 for every movie (84/84; audible OP tracks 1,946,000 stereo frames each = 40.5417 s).
- Audible movies: **movie_68, movie_69, movie_70** (= T_PRERENDER_OP_EN.mp4, T_PRERENDER_OP_JP.mp4, T_PRERENDER_OP_SC.mp4). All three have identical decoded original PCM (s16le sha256 `4a828b2f4f8034d4…`, 7,784,000 B each) and identical metrics:

| metric | value |
|---|---|
| stereo lag-0 corr | **0.9951395144604087** (rounds 0.99514) |
| stereo lag-0 SNR | **20.133153042479115 dB** (rounds 20.13) |
| mono lag-0 corr | 0.9975387847104815 |
| mono lag-0 SNR | 23.082460880254196 dB |
| best lag | **0 samples / 0.0 ms** (both mono search and stereo) |
| orig RMS / port RMS (s16le) | 13461.959 / 13385.189 |
| orig/port peak abs | 32768 / 32768 |
| nonzero interleaved samples | orig 3,839,262 / port 3,839,283 |

- My Server-2025 regen bytes give the same audio verdict (corr 0.995094 / SNR 20.0931 dB at lag 0; all 81 silent exact-zero) — small delta vs canonical due to the 3-file AAC encoder determinism difference, still PASS.

### 5. Decoded video samples, black frames and geometry (0 mismatches)

5 deterministic sample positions per movie = 425 pairs. Frames are extracted with `-ss <t>` from source and port, converted to 1280x720 yuv420p. Seek accuracy self-test: `-ss` extraction was byte-identical to frame-exact `select=eq(n,N)` for movie_00 (orig + port) and movie_02 (orig + port), so `-ss` timing is trustworthy.

- Thresholds: SSIM-Y >= 0.90, PSNR-Y >= 25 dB, black frame (mean Y <= 20, limited-range black=16) must stay black.
- Overall: `ssim_y_min 0.943312`, `ssim_y_mean 0.994987`, `psnr_y_min 32.256`, `psnr_y_mean 45.977` dB; black_regressions `[]`.

Per original resolution:

| orig res | samples | SSIM-Y min / mean | PSNR-Y min / mean | PSNR-YUV min / mean |
|---|---|---|---|---|
| 2560x1440 | 330 | 0.983154 / 0.997334 | 39.946 / 46.055 | 40.673 / 46.782 |
| 1920x1080 | 90 | 0.943312 / 0.986417 | 32.256 / 45.765 | 33.726 / 46.541 |
| 1320x600 | 5 | 0.993169 / 0.994295 | 42.324 / 44.585 | 43.380 / 45.440 |

- Worst samples: movie_04 `T_PRERENDER_PAINFUL.mp4` sample 4 frame 270 (SSIM 0.943312, PSNR-Y 32.256), sample 2 frame 150 (0.955732 / 33.109), sample 1 frame 90 (0.967586 / 40.288); then movie_10 `T_SPECIALART_000.mp4` sample 2 frame 72 (0.968758), movie_84 `T_PRERENDER_PUNISHMENT.mp4` sample 2 frame 96 (PSNR 33.937). Only 1/425 sample below SSIM 0.95 and 3/425 below PSNR 35 dB — all on high-motion prerenders re-encoded to 720p.
- Black frames observed at sampled positions (mean Y orig -> port): movie_01 f16 16.0 -> 16.0; movie_05 f62 18.091 -> 18.103; movie_06 f62 17.708 -> 17.683; movie_72 f20 16.0 -> 16.0. None became non-black.
- Geometry (movie_00 1320x600 -> 1280x582 active + 69 pad rows top and 69 bottom): top pad band mean Y 16.017–16.029, bottom pad band mean Y 16.0, max pad row mean 16.535 (all <= 20); SSIM vs original through the same scale+pad 0.993169–0.994708 vs SSIM vs a wrong direct 1280x720 stretch reference 0.533077–0.543639. The aspect-preserving pad placement is confirmed by the 0.45 SSIM gap against the negative control.

### 6. Determinism finding — Windows Server 2025 vs Server 2022 AAC encoder output

Evidence: `reports/evidence/par09/agent54/regen_determinism.json`, `op_component_diff_68.json`, `op_component_diff_69.json`, `op_component_diff_70.json`, `p09b_evidence_regen_server2025.json`.

- Re-run of `tools/ps4/prepare_movies.py --policy uniform720` from fresh originals on agent-54 (Windows Server 2025 10.0.26100, Intel Xeon Platinum 8573C), same pinned FFmpeg 9.1 (`ffmpeg.exe` sha256 `ed8f66cb…`, `ffprobe.exe` sha256 `df0199f6…`): 85/85 outputs, 118,386,372 B, pack_digest `d4e3936963cb1e1dba35223b641103b656b65832edce2dc0eaadb67c9fc26ab3`, raw manifest sha256 `f52b72ec…`.
- 82/85 outputs byte-identical to shipped `370f53cf…`; mismatches are only the 3 audible OP movies:

| idx | file | regen bytes / sha256 | shipped bytes / sha256 | delta |
|---|---|---|---|---|
| 68 | T_PRERENDER_OP_EN.mp4 | 20,567,662 / `683c4f667e4d…` | 20,567,661 / `6badd1bab26d…` | +1 B |
| 69 | T_PRERENDER_OP_JP.mp4 | 20,693,765 / `99496d2eae1c…` | 20,693,764 / `a72717add208…` | +1 B |
| 70 | T_PRERENDER_OP_SC.mp4 | 20,171,957 / `fcf47ecda296…` | 20,171,956 / `bf4044890a1f…` | +1 B |

- Component diff (`compare_mp4_samples.py`): per movie, video track `vide` has 973/973 identical sample sizes and identical mdat video bytes; audio track `soun` has 1902 samples with 992/1902 sample sizes differing and net −1 B in canonical (regen +1 B). Container structure/box layout unchanged.
- Isolated with an audio-only probe (`op_audio_only.m4a` = original OP audio copied with `-map 0:a:0 -c:a copy`, 1,616,640 B, sha256 `093d399d…`; command `ffmpeg -v error -y -i op_audio_only.m4a -map 0:a:0 -c:a aac -b:a 128k -ar 48000 -ac 2 -f adts out.adts`). 2x2 host matrix with identical FFmpeg binary and input:
  - Windows Server 2022 (10.0.20348), Intel Xeon 8370C (agent-30): 655,112 B, sha256 `cf2a715cb268bc8d…` — matches canonical OP audio.
  - Windows Server 2022 (10.0.20348), AMD EPYC 7763 (agent-28): 655,112 B, sha256 `cf2a715cb268bc8d…` — matches canonical.
  - Windows Server 2025 (10.0.26100), Intel Xeon 8573C (agent-54): 655,113 B, sha256 `c29ca574856a8e47…` — differs.
  - Windows Server 2025 (10.0.26100), AMD EPYC 9V74 (agent-58): 655,113 B, sha256 `c29ca574856a8e47…` — differs.
  - `-cpuflags -avx2`: 655,116 B, `8811bbd1276c1167…` on **both** OS builds (cross-OS equal); `-cpuflags 0`: agent-54 655,120 B `3f1f523d…` vs agent-28 655,125 B `29fcabfd…` (cross-OS differ); decoded original PCM identical cross-OS (f32le 15,568,000 B sha256 `6a145048…`).
- Conclusion: OS build (UCRT/toolchain floating-point behaviour inside the FFmpeg AAC encoder), not CPU vendor/SIMD, separates the outputs. The shipped canonical pack corresponds to the Server-2022 result (a30/a28 both reproduce `a670e088`). **Not a defect in the shipped payloads**, but any future claim that a rebuild "reproduces a670e088 from originals" must pin Windows Server 2022 build 20348 (or document the 3-file +1 B AAC delta when running on 26100). P09-A's Server-2022 regen PASS stands.

### 7. Stale tracked manifest corroborated (pre-existing, out of P09-B scope)

- `analysis/video/prepared_movies_manifest.json` in this checkout (main `b4908bf5`): 165,744 B, sha256 `1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab` != shipped `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f` (292,017 B, `generated_utc 2026-12-31T23:57:58Z`, `pack_digest_sha256 a670e088…`).
- Already flagged by agent-30 (P09-A) and agent-28 (P09-D); fix commit `4b760064` ("commit uniform720 prepared_movies_manifest 370f53cf in tree…") is on `origin/agent-30/help-p95`. Not duplicated here.

### 8. Scope boundaries

- In scope (this report): media metadata, streams, durations, codecs, manifest record accuracy, decoded audio PCM and sampled decoded video frames of the 85 movies: original vs canonical port payloads.
- Not in scope / other rows: PS4 on-device playback, runtime decode/sync tracing (P09-C), PKG staging/boot staging (P09-D), host frame-sampling audit (P09-E), uniform720 manifest regeneration (P09-A). My 425-frame SSIM/PSNR check overlaps P09-E methodologically but was run independently from the same canonical payload set.
- uniform720 is a lossy 0.2446x re-encode by design; the SSIM/PSNR/audio-correlation figures quantify the expected encode delta versus the original shipping media, not a bit-exact codec expectation.

## Changes

Added on branch `agent-54/help-par09` (no original media, no binaries, no secrets):

| file | bytes | sha256 | purpose |
|---|---|---|---|
| `tools/ps4/par09/agent54/verify_p09b_media.py` | 55,150 | `a83b936a119abcdae31452ee43ec590e617ec9477524c82cae8cba35e40a41d9` | full P09-B verifier (payload identity + pack digest, ffprobe metadata/stream/envelope, manifest record accuracy, full-decode audio silence/corr/SNR/lag, 425-frame SSIM/PSNR/black/geometry) |
| `tools/ps4/par09/agent54/probe_stream_extras.py` | 6,829 | `f9c113bfe977ebc36d744cae5c5211173a4b30120493cf12de71c2fb7b6fa5e2` | supplementary descriptor probe (codec tags, color tags, SAR/DAR, field order, audio descriptors); classifies expected recipe diffs vs unexpected |
| `tools/ps4/par09/agent54/compare_mp4_samples.py` | 5,119 | `b8c87ac60af7c9255503432d5751371169a9f730d4da7f1866094177b7222822` | MP4 sample-table diff (vide/soun sample size tables, mdat payload) used to isolate the determinism diff to AAC |
| `reports/evidence/par09/agent54/p09b_evidence_canonical.json` | 337,734 | `d0c69129b45ec9a83fc30209c1c72ace29cdf12969540c5d99b6142da7f72190` | canonical-mode run evidence (PASS, 0 mismatches; all 85 movie records, audio rows, 425 frame samples, geometry) |
| `reports/evidence/par09/agent54/p09b_evidence_regen_server2025.json` | 338,535 | `bc37c9a4bdd30dbfa31d12238f5e2d932b1be97bf1dde8eb415ca12e2df49bba` | regen-mode run evidence on Server-2025 bytes (MISMATCH 4 = 3 OP payloads + pack digest; all other checks 0) |
| `reports/evidence/par09/agent54/stream_extras.json` | 35,797 | `f350a9f65b1b8179965c55fa4aef840420df44451485869c48f802404cc4857b` | stream descriptor distributions + 169 expected recipe diffs + 0 unexpected |
| `reports/evidence/par09/agent54/regen_determinism.json` | 8,042 | `a1a4f035baa18311347052399e9a9dce00688367820f0d56844b81221d0836be` | 2x2 host matrix + cpuflags/PCM controls + shipped vs regen hashes |
| `reports/evidence/par09/agent54/op_component_diff_68.json` | 2,219 | `c812c9c916acd32a5fdf4dc74da14db46e49f24fe889e4dacb7e27de28607ccd` | per-track sample table diff movie_68 canonical vs Server-2025 regen |
| `reports/evidence/par09/agent54/op_component_diff_69.json` | 2,219 | `681c1df0581678b9a4af4e8f03840116a67f8e30adde2db0b66443fda8d33cc4` | same for movie_69 |
| `reports/evidence/par09/agent54/op_component_diff_70.json` | 2,219 | `05f289601c0039290dc4e4b695e1d8221b95d3e141cd9f79a6a440411edca0a7` | same for movie_70 |
| `reports/helpers/par09-agent-54.md` | — | — | this report |

`verify_p09b_media.py` supports `--port-payload-source {regen,canonical}` (canonical: compare port dir to shipped manifest, record raw regen-manifest differences as `raw_regen_output_diff_count`; regen: count them as mismatches), `--no-audio`, `--no-frames`, `--workers N`; returns exit 0 on PASS, 2 on mismatch.

## Verification

Toolchain pins: Python 3.12.10, numpy 2.6.0, FFmpeg 9.1 essentials build (`ffmpeg.exe` sha256 `ed8f66cb877087a96f5bbb40a2944f0e764f2ad8870d5cb647360d912e62bc07`, `ffprobe.exe` sha256 `df0199f606faa88e9ad192732a7c3987acfb647663534c297772e17730611a08`, zip sha256 `b9bbbb3a…`). Host OS Windows Server 2025 (10.0.26100), Intel Xeon Platinum 8573C, 4 CPUs.

1. Fresh original carve (85/85, 484,012,981 B) with `tools/video/extract_videos.py --out-dir C:\dgps4-a54\work\par09\original_video --manifest C:\dgps4-a54\work\par09\original_extracted_manifest.json --ffprobe <pinned> --ffmpeg <pinned>` (original cache ensured with `python bin\ps4-fetch.py ensure`). Manifest sha256 `8137ec652d9c359015dedd07ffe1ad37a831324c158679382f9e578306e164d6`. Compared to committed `analysis/video/extracted_manifest.json` (`5a3c8e2b…`): all video summary/references/compatibility/source fields equal; differences only `extraction.out_dir`, `generated_utc`, per-video `extracted_path`.

2. Uniform720 regen on this Server-2025 host with `tools/ps4/prepare_movies.py --policy uniform720` from the fresh originals + pinned FFmpeg -> `C:\dgps4-a54\work\par09\prepared_720\movies` (85 files), raw manifest `prepared_manifest_raw.json` 180,478 B sha256 `f52b72ec930877c2a42aaaf7ef4f856ab156f57049a82ea09ba4876c9dac3b46`, pack_digest `d4e39369…`, output 118,386,372 B, escalated 19. Compared to shipped `shipped_manifest_370f53cf.json` (292,017 B sha256 `370f53cf…`): 82/85 byte-identical, movies 68/69/70 +1 B each (sizes/sha in section 6).

3. Determinism isolation: `compare_mp4_samples.py` per OP movie (-> `op_component_diff_{68,69,70}.json`), audio-only ADTS matrix on 4 hosts (a30/a28 = Server 2022; a54/a58 = Server 2025) + `-cpuflags -avx2` / `-cpuflags 0` controls + decoded PCM control (-> `regen_determinism.json`).

4. Canonical payload verifier (final run, 108.21 s, 4 workers):

```
python tools\ps4\par09\agent54\verify_p09b_media.py ^
  --original-dir C:\dgps4-a54\work\par09\original_video ^
  --original-manifest C:\dgps4-a54\work\par09\original_extracted_manifest.json ^
  --committed-extracted-manifest analysis\video\extracted_manifest.json ^
  --prepared-dir C:\dgps4-a54\work\par09\canonical_port ^
  --prepared-manifest C:\dgps4-a54\work\par09\prepared_manifest_raw.json ^
  --shipped-manifest C:\dgps4-a54\work\par09\shipped_manifest_370f53cf.json ^
  --port-payload-source canonical ^
  --ffmpeg C:\dgps4-cache\tools\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffmpeg.exe ^
  --ffprobe C:\dgps4-cache\tools\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffprobe.exe ^
  --json-out C:\dgps4-a54\work\par09\p09b_evidence_canonical.json --workers 4
```

Exact output:

```
VERDICT PASS mismatches=0 movies=85 wall=108.21s
  original_payload_identity: {"mismatch_count": 0}
  prepared_payload_identity: {"mismatch_count": 0, "pack_digest_ok": true}
  raw_regen_inputs_vs_fresh_originals: {"mismatch_count": 0}
  metadata_streams: {"mismatch_count": 0, "movies_compared": 85, "fps_equal_count": 85, "nb_frames_equal_count": 85, "audio_presence_equal_count": 85}
  port_output_envelope: {"violation_count": 0}
  manifest_record_accuracy: {"mismatch_count": 0}
  audio_decoded_samples: {"mismatch_count": 0, "original_digitally_silent": 81, "silent_preserved_exact_zero": 81, "silent_became_audible": 0}
  video_decoded_samples: {"mismatch_count": 0, "total_sample_pairs": 425, "ssim_y_min": 0.943312, "ssim_y_mean": 0.994987, "psnr_y_min": 32.256, "psnr_y_mean": 45.977, "black_regressions": []}
```

5. Same verifier on my Server-2025 regen bytes (`--port-payload-source regen`, `--prepared-dir ...\prepared_720`, 107.51 s) — exact output tail:

```
VERDICT MISMATCH mismatches=4 movies=85 wall=107.51s
  original_payload_identity: {"mismatch_count": 0}
  prepared_payload_identity: {"mismatch_count": 3, "pack_digest_ok": false}
  raw_regen_inputs_vs_fresh_originals: {"mismatch_count": 0}
  metadata_streams: {"mismatch_count": 0, "movies_compared": 85, "fps_equal_count": 85, "nb_frames_equal_count": 85, "audio_presence_equal_count": 85}
  port_output_envelope: {"violation_count": 0}
  manifest_record_accuracy: {"mismatch_count": 0}
  audio_decoded_samples: {"mismatch_count": 0, "original_digitally_silent": 81, "silent_preserved_exact_zero": 81, "silent_became_audible": 0}
  video_decoded_samples: {"mismatch_count": 0, "total_sample_pairs": 425, "ssim_y_min": 0.943312, "ssim_y_mean": 0.994987, "psnr_y_min": 32.256, "psnr_y_mean": 45.977, "black_regressions": []}
```

Mismatches list: `movie_68 port payload 683c4f667e4d/20567662 != shipped manifest output 6badd1bab26d/20567661`, `movie_69 ... 99496d2eae1c/20693765 != a72717add208/20693764`, `movie_70 ... fcf47ecda296/20171957 != bf4044890a1f/20171956`, `pack_digest recomputation differs from shipped manifest` (recomputed from disk `d4e39369…` vs declared `a670e088…`; note the raw manifest's own `pack_digest_sha256` is `d4e39369…` — the pack_digest recipe string was recomputed from disk, not trusted).

6. Stream extras probe (`probe_stream_extras.py`, 170 ffprobe runs): `unexpected_stream_diff_count: 0`, `expected_recipe_diff_video_movies: 85`, `expected_recipe_diff_audio_movies: 84`, histogram `video:profile,level 68`, `video:level 17`, `audio:bit_rate 84`.

7. Seek self-test: `-ss` frame extraction byte-identical to `select=eq(n,N)` (movie_00 frame 12 orig+port; movie_02 frame 59 orig+port).

8. Owner P09-B claim cross-check (owner board note 02:28Z: 81/84 original tracks digitally silent preserved, OP 68/69/70 audible): reproduced exactly on canonical bytes — 81/81 exact-zero preserved, 3 audible OP movies, corr 0.995140, SNR 20.133 dB, lag 0. (Owner's stated PASS 15/15 matches my independent 0-mismatch canonical run.)

9. `git` state: branch `agent-54/help-par09`, all changed files under `tools/ps4/par09/agent54/` and `reports/{evidence,helpers}/par09*`; no media committed.

## Handoff / Next steps

- **Owner agent-4:** P09-B can cite this report and `reports/evidence/par09/agent54/p09b_evidence_canonical.json` as an independent PASS (0 mismatches) on the canonical `c1d9a22a` payloads; no defect found in movie metadata, stream descriptors, manifest records, audio or sampled video of the canonical port movies. The owner's P09-B claim (81/84 silent preserved, OP 68/69/70 corr 0.99514 / SNR 20.13 dB / lag 0) is reproduced.
- **For P09-A / integrator:** add a provenance note that byte-exact uniform720 reproduction of `pack_digest a670e088` is pinned to Windows Server 2022 (10.0.20348) with FFmpeg 9.1 (`ed8f66cb…`); a Server 2025 (10.0.26100) host deterministically yields `d4e39369…` with movies 68/69/70 +1 B (AAC samples only). This is an encoder/OS effect (confirmed on 4 hosts, Intel+AMD, with `-cpuflags` and decoded-PCM controls), not a payload problem and not a reason to alter the shipped pack. If a future fix task wants cross-OS reproducible regen, the AAC encoder invocation/env would need a separate investigation (out of P09-B scope).
- **Stale manifest:** `analysis/video/prepared_movies_manifest.json` `1df0c144…` on main remains stale until `origin/agent-30/help-p95` (`4b760064`) is merged; already covered by P09-A/P09-D, no action needed from P09-B.
- **Out-of-row pending items** remain P09-C PS4 runtime playback (owner note: OpenH264 OFF / PS4 canonical blocked) and P09-D successor `327885d2` PKG blocked (agent-28); nothing in P09-B changes those.
- **Re-run:** use the command in Verification step 4 against any new payload set; expected exit 0 / `VERDICT PASS mismatches=0`. For a local regen on a non-20348 host expect the 4 determinism mismatches shown in step 5.
