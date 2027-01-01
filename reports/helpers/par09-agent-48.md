# par09 — helper agent-48: independent original-vs-port P09-A/B/E verification + fix09 re-review

## Summary

Helper work on `par09` (original-vs-port parity: movies, manifest, playback).
Branch `agent-48/help-par09`, started from `origin/main` `46cf8cff`; current
`origin/main` at report time is `c51e21314b54c6527e39877aeffbe926511fe54d`
(2027-01-01 04:34:48Z, still tracks the stale manifest `1df0c144...`).

All numbers below were produced independently on this RDP from the original
pak (`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks\PUKEY_GODDESS_SHOT_TRICK-Windows.pak`,
592,471,391 B, sha256 `5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb`)
and the canonical shipped payloads, with pinned FFmpeg 9.1-essentials:

| Item | Result |
|---|---|
| Host / tools | Windows Server 2022 build 20348; AMD EPYC 7763 (4 logical CPUs); `ffmpeg.exe` sha256 `ed8f66cb877087a96f5bbb40a2944f0e764f2ad8870d5cb647360d912e62bc07`, `ffprobe.exe` sha256 `df0199f606faa88e9ad192732a7c3987acfb647663534c297772e17730611a08` |
| P09-A independent (inventory / manifest / payloads) | **PASS** — fresh pak extraction 85/85, 484,012,981 B, 0 diffs vs committed `analysis/video/extracted_manifest.json`; canonical manifest `370f53cf...` 292,017 B, `uniform720`, 85/85 transcode, `escalated=0`; recomputed `pack_digest` `a670e088...`; 85/85 prepared payloads 118,386,369 B match manifest |
| P09-B independent (metadata / streams / decoded audio) | **PASS** — 85/85 pairs 0 metadata mismatches, max video duration delta 0.042 ms; 84 audio tracks, 81/84 digital silence preserved bit-exact, audible `[68,69,70]`: correlation 0.997539, SNR 23.082 dB, lag 0, PCM frames delta 0 |
| P09-E independent (all-frame SSIM/PSNR + sampled + blackdetect) | **PASS** — 85 movies, 8,811 frames compared, 0 errors/frame-count mismatches; SSIM min 0.93488 @ movie 4, PSNR min 33.15 dB @ movie 4; 422 sampled frames; 92 pixel-identical frames; black 6.567 s original vs 6.6 s prepared, 0 introduced/lost black segments; owner evidence cross-check 1530 fields, 0 diffs |
| P09-C spot (PS4 decode backend) | Owner host-playback PASS not re-run here; independent local rescan of peer-staged canonical binaries: canonical ELF `a1b86d9f...` and eboot `38ff5b9e...` contain **no** compiled OpenH264/FFmpeg software decoder symbols (0 `CWelsDecoder`, 0 `WelsCreateDecoder`, 0 `ps4-openh264-software-decode`, 0 `avcodec_*`). Canonical PS4 software decode remains **BLOCKED**, console playback **PENDING**. Successor `cand961` ELF `881542f9...` / eboot `18424a6a...` do contain OpenH264 symbols; PKG `961a4c82` not staged here. |
| fix09 re-review (`origin/agent-1/fix09` @ `28aa3efddec47b59c20b23cf1b5eea4e3e058ede`) | **PARTIAL FIX / REMAINING MISMATCHES** — tracked manifest/fragments match canonical `370f53cf`, `escalated=0`, asset tests pass, default-cache `--verify-only` passes 85/85, stale manifest rejected; **but** canonical package staged layout still rejected, `tests/runtime/runtime_tests.cpp` has 73 failures on the new manifest, and full regen byte-reproducibility is host-dependent on this RDP |

Evidence files (committed on this branch):

- `reports/evidence/par09/agent48/p09_agent48_independent.json` — 304,925 B, sha256 `06281e2b6ec6825224dacd947d0205c5a1c3fbb841cef3c7ce50feeaefa59217`
- `reports/evidence/par09/agent48/fix09_review.json` — 21,749 B, sha256 `a5ac95258cda975d611818a79e7e892a023050d4b69388b5963eaeb56e218739`
- `reports/evidence/par09/agent48/p09_backend_spot.json` — 2,978 B, sha256 `05989e15f11fb3db98eb10867aa9bc30adaa9b4664f507c1eeadc0bcc97d8d7`

No production source, original media, binaries, PKG extracts or secrets were
committed. No owner/peer branch files were modified.

## Findings

### 1. P09-A independent original inventory and canonical manifest/payloads — PASS

- `tools/video/extract_videos.py` freshly carved all 85 movies from the pinned
  original pak into `work/par09/orig_fresh` (85 files, 484,012,981 B; manifest
  `work/par09/orig_fresh_manifest.json`, sha256
  `a617d719739cab62f23c5d398dd5c54cd27ba2fc4407ff33c9bea129063e5ac6`).
  All 85 records (index/filename/category/pak_path/bytes/sha256) equal the
  committed `analysis/video/extracted_manifest.json` (`5a3c8e2b...`), and all
  85 files on disk match bytes+sha256.
- Original inventory distribution confirmed: resolutions `1920x1080` 18,
  `2560x1440` 66, `1320x600` 1; profiles `High@L4.2` 17, `Main@L4.2` 1,
  `Main@L3.1` 1, `Main@L5.0` 66; fps `24/1` 75, `30/1` 10; audio AAC-LC
  48000 Hz stereo 84, none 1; PS4 actions copy 18, remux_faststart 1,
  transcode_1080p 66.
- Canonical shipped manifest `work/par09/cand_manifest_370f53cf.json` is
  292,017 B, sha256
  `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`
  (byte-identical to fix09 tracked manifest): `dgps4.prepared-movies.v1`,
  policy `uniform720`, 85 videos all `transcode`, `summary.escalated=0`,
  output bytes 118,386,369, all outputs 1280x720 `High@L4.0`. Independently
  recomputed `pack_digest` from the 85 lines
  `index\taction\tinput_sha256\toutput_sha256\toutput_bytes\n` =
  `a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa`
  (matches recorded).
- Canonical payloads extracted from the canonical package
  (`work/par09/canon/movies`, 85 mp4 + manifest): 85/85 match manifest
  bytes+sha256, total 118,386,369 B, no extra/missing mp4.
- `origin/main` (`c51e2131`), `origin/agent-2/p95` (`a520f1f1`) and
  `origin/agent-51/p93` still track the stale action-policy manifest
  `1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab`
  (165,744 B) and old fragment `326d39c7...`; stale vs canonical mismatch
  (P09-A M1) remains on main and is fixed only on `agent-1/fix09`.

### 2. P09-B independent metadata and decoded PCM — PASS

- ffprobe on all 85 original/prepared pairs: 0 mismatches in container size,
  WxH, video codec H.264, fps, `nb_frames`, audio presence/codec/profile/
  sample rate/channels; max video duration delta 0.042 ms; max audio duration
  delta 0.0 ms.
- Full audio decode to PCM s16le 48 kHz stereo: 84 tracks (movie 51 has no
  audio stream); 81/84 tracks are digital silence on both sides and their PCM
  sha256 are identical; max PCM frame delta 0. Audible tracks are exactly
  `[68, 69, 70]` (the three OP logos): each has 3,892,000 stereo frames
  (1,946,000 compared mono samples), RMS original 13261.626 / prepared
  13214.248, gain 0.996427, correlation 0.997539, SNR 23.082 dB, lag 0
  stereo frames. (My mono-downmix correlation/SNR; values differ slightly
  from a stereo-flat calculation but agree on lag 0 and pass thresholds.)

### 3. P09-E independent all-frame visual + blackdetect — PASS

- Compared every aligned frame of all 85 movies using FFmpeg 9.1 ssim+psnr
  filters: original scaled/padded with the canonical uniform720 recipe
  `scale=1280:720:force_original_aspect_ratio=decrease:force_divisible_by=2,pad=1280:720:(ow-iw)/2:(oh-ih)/2:black,format=yuv420p`
  vs prepared payload as-is. 8,811 frames compared (exact match to expected
  frame counts), 0 ffmpeg errors, 0 missing frames.
- SSIM-all min 0.93488 at movie 4; PSNR-avg min 33.15 dB at movie 4;
  median of per-movie SSIM medians 0.99659; median of per-movie PSNR medians
  45.625 dB. Counts: 1,867 frames < 0.98 SSIM, 13 frames < 0.95 SSIM, 26
  finite frames < 35 dB PSNR, 0 frames < 30 dB PSNR; 92 frames pixel-identical
  (PSNR `inf`); no frame below the 0.80 SSIM / 20 dB PSNR mismatch floors.
- Sampled quantile frames (0/25/50/75/100%): 422 frames total, min SSIM
  0.93488, min PSNR 34.73 dB (the 33.15 dB frame is not at a sampled quantile).
- `blackdetect=d=0.04:pic_th=0.98:pix_th=0.10` both sides: original total
  6.567 s, prepared 6.6 s, movies with black segments `[1, 3, 4, 5, 6, 8, 9,
  68, 69, 70, 72]`; 0 prepared-only black segments and 0 original-only black
  segments.
- Cross-check against owner evidence `work/par09/owner_row_e.json`: 1,530
  compared fields across all 85 movies (frame counts, worst SSIM/PSNR indices
  and values, min/median/mean stats, pixel-identical counts, below-threshold
  counts, black seconds, sampled counts), 0 diffs.

### 4. P09-C PS4 decode backend spot check

Canonical ELF/eboot and cand961 ELF/eboot were copied over SSH from
`agent-4` `work/p93_a4` and re-hashed locally (`p09_backend_spot.json`):

| File | Bytes | sha256 | `CWelsDecoder` | `WelsCreateDecoder` | `ps4-openh264-software-decode` | `avcodec_open2` |
|---|---:|---|---:|---:|---:|---:|
| canonical ELF (`canon/drunken_goddess.elf`) | 8,561,560 | `a1b86d9f...` | 0 | 0 | 0 | 0 |
| canonical eboot (`canon_extract/uroot/eboot.bin`) | 6,904,240 | `38ff5b9e...` | 0 | 0 | 0 | 0 |
| cand961 ELF | 9,092,056 | `881542f9...` | 45 | 2 | 1 | 0 |
| cand961 eboot | 7,382,464 | `18424a6a...` | 13 | 1 | 1 | 0 |

Both canonical binaries contain the unconditional ON/OFF diagnostic strings
(`DG_VIDEO_ENABLE_OPENH264=OFF` and `=ON`, `OpenH264 v2.6.0 software decode
hook`, "decoder produced only ..."), which are compiled in for both builds and
are not decoder evidence. With zero ON-only decoder symbols, the canonical
PKG (`c1d9a22a...`, owner pin; PKG not staged here) has no compiled software
video decoder, so PS4 movie decode is **BLOCKED** on that artifact and console
playback is **PENDING** (no PS4 hardware). `cand961` has OpenH264 symbols but
its PKG `961a4c82...` is not staged on this RDP; no console PASS is claimed.

### 5. fix09 (`origin/agent-1/fix09` @ `28aa3efd`) re-review — FIXED items and remaining mismatches

Independent checks in detached worktree `work/wt_fix09` (`git worktree add
--detach ... origin/agent-1/fix09`), all recorded in
`reports/evidence/par09/agent48/fix09_review.json`:

**Confirmed fixed / passing:**

- Tracked `analysis/video/prepared_movies_manifest.json` = 292,017 B sha256
  `370f53cf...`, **byte-identical** to the canonical shipped manifest
  `work/par09/cand_manifest_370f53cf.json`; recomputed `pack_digest`
  `a670e088...`; `summary.escalated=0`; `output.out_dir` POSIX label
  `C:/dgps4-cache/analysis/video_prepared_720`; recipe carries
  `uniform720_escalated_contract` and `regenerated_from`.
- `analysis/video/video_fragment_uniform720.json` (58,168 B sha256
  `b6801f6b473da8977bf0d850b4508d3d8fe31f9eb403a5292c948f507c223f6e`) and
  `analysis/video/video_fragment.json` (same sha) each have 85 entries whose
  `sha256`+`raw_size` match the canonical manifest outputs (0 mismatches).
- `pytest tests/assets/test_build_movie_pack.py`: **15 passed, 33 subtests
  passed** (1.53 s) when canonical payloads are present at the default cache
  path (without cache payloads: 14 passed, 1 skipped).
- `build_movie_pack.py --verify-only --policy uniform720` with canonical
  payloads at the default cache path `C:/dgps4-cache/analysis/video_prepared_720`
  returned rc=0: `outputs=85 input=85 size=85 sha256=85 probe=85 faststart=85
  ctts=85 frames=85 fps=85 duration=85 audio=85 meta=85 decode=85 errors=0`,
  output bytes 118,386,369, pack digest `a670e088...`, manifest sha
  `370f53cf...`, fragment sha `b6801f6b...`, `wrote=False mode=verify-only`.
- Stale manifest negative control (`1df0c144...` + main fragment against the
  85 canonical mp4s) rejected rc=1 with **66 validation errors** (policy
  `action` != `uniform720`, non-POSIX `output.out_dir`, copy/1320x600/Main@L31
  per-movie errors, ...).

**Remaining mismatches in `28aa3efd`:**

1. **Canonical staged layout still rejected (M2 not fixed).** With the
   canonical package layout `uroot/movies/*.mp4` + `uroot/movies/prepared_movies_manifest.json`,
   `build_movie_pack.py --verify-only --out-dir <uroot>` fails rc=1:
   `FAILED: prepared manifest validation found 1 error(s) — ERROR: unexpected
   files in .../uroot/movies: ['prepared_movies_manifest.json']`
   (`tools/ps4/build_movie_pack.py:643-647` expects only `movie_XX.mp4` in
   `movies/`). Removing the manifest from `movies/` clears that error, but
   then `--verify-only` at a non-default `--out-dir` fails the fragment check:
   `existing fragment .../video_fragment_uniform720.json is stale (1
   difference(s)) — ERROR: existing fragment source_root differs from freshly
   derived value` because `build_fragment_doc` derives `source_root` from the
   `--out-dir` argument (`:1350`), not from the manifest's `output.out_dir`
   label; the committed fragment pins `C:/dgps4-cache/analysis/video_prepared_720`.
   Consequently `--verify-only` only passes when payloads are staged at that
   literal default cache path.
2. **`tests/runtime/runtime_tests.cpp` was not updated for the canonical
   manifest** — standalone CMake build (`-S work/wt_fix09/tests/runtime
   -B work/build_fix09_runtime -G Ninja -DCMAKE_BUILD_TYPE=Release
   -DCMAKE_CXX_COMPILER=g++`) succeeded, but `dg_runtime_tests.exe` fails:
   `checks=6694`, `failures=73`, `foundation_failures=73`, `TESTS FAILED`
   (lifecycle/fade/renderer/audio/av_runtime failures 0). Breakdown: 23 direct
   assertions still pin stale values (`json.size()==165744`, sha `1df0c144...`,
   copy 18 / remux_faststart 1 / transcode 66, resolutions 1280x720=66,
   1320x600=1, 1920x1080=18, output bytes 376766973, digest `0ad3fad8...`,
   action-policy per-movie fields at lines 138-146/178-181; output report
   lines 1048-1052 hardcode `1df0c144...`) and 64 FAIL lines come from 9
   compact-JSON mutation fixtures whose byte patterns no longer exist in the
   2-space pretty CRLF manifest (`bad-schema`, `payload-committed`,
   `pack-digest-mismatch`, `output-relpath-traversal`, `fps-zero-denominator`,
   `unknown-action`, `missing-no-ctts`, `faststart-box-order`,
   `digest-disabled`). The commit touched `tests/assets/` only, not
   `tests/runtime/`.
3. **Full regen determinism is host-dependent; `--generated-utc` alone does
   not reproduce `370f53cf`.** Running fix09 `prepare_movies.py --policy
   uniform720` from the fresh originals with pinned FFmpeg 9.1, pinned
   `--generated-utc 2026-12-31T23:57:58Z`, `--jobs 6 --x264-threads 1`
   returned rc=0, 85/85 ok, `escalated=0`, but produced output 118,386,056 B,
   `pack_digest` `a24bbf3f...`, manifest 292,018 B sha256
   `49d5abeb...`. 72/85 payloads are byte-identical to canonical; 13/85
   differ only in the H.264 elementary stream (indices `12,13,17,19,23,24,
   40,41,71,74,77,80,83`, delta bytes `-191,-257,+45,+1,0,-4,+53,+12,+25,
   +20,+55,-75,+3`, total -313 B; audio streams identical for all 13; same
   x264 core 165 r3223 / Lavc 63.24.100 and identical x264 SEI options).
   Re-encoding movie 12 twice with the exact manifest `ffmpeg_args` from the
   fresh original is deterministic on this host (both runs sha256
   `b5b4b841...`) but does not equal canonical `247bd7ec...`. Manifest diffs
   vs canonical are only `wall_seconds` (153.096 vs 14.341, +1 byte) and the
   13 output records/summary output bytes/digest. Observation: this RDP is AMD
   EPYC 7763; agent-25 (Intel Xeon Platinum 8573C, same Windows build 20348,
   same ffmpeg sha) reported 85/85 regen identical to canonical. Hypothesis
   (not root-caused): CPU/SIMD-dependent x264 output; also `summary.wall_seconds`
   is still run-dependent even with pinned `generated_utc`. The canonical
   payloads/manifest remain truthful and self-consistent; the caveat is only
   for bit-exact cross-host regeneration claims.

## Changes

Added on branch `agent-48/help-par09` (no production files touched):

- `tools/ps4/par09/agent48/verify_par09_independent.py` (41,512 B, sha256
  `6f38ff1e14da559d086f03d974b534ac712173ef023330420f82355271ad88e`) —
  standalone stdlib + FFmpeg 9.1 verifier for P09-A/B/E and fix-tree
  manifest/fragment/stale checks.
- `tools/ps4/par09/agent48/build_fix09_review.py` (14,196 B, sha256
  `d73a5fe2fb831ef716cba83a92e6f0405fd6cea8e6f8be903557e68436cd278c`) —
  builds `fix09_review.json` from logs/work products.
- `tools/ps4/par09/agent48/build_backend_spot.py` (1,936 B, sha256
  `4be221f9a640cd86e17b9384364d7f907ef91195b6fd032bbf7c1d708704c8cd`) —
  builds `p09_backend_spot.json` from locally re-hashed ELF/eboot binaries.
- `reports/evidence/par09/agent48/{p09_agent48_independent.json,fix09_review.json,p09_backend_spot.json}`
  (hashes/sizes above).
- `reports/helpers/par09-agent-48.md` (this report).

Scratch work only under `C:\dgps4-a48\work\par09\` (fresh originals, regen
outputs, logs, detached `work/wt_fix09` worktree) and
`C:\dgps4-cache\tools\ffmpeg\...`; none committed. The stale canonical cache
directory was restored to canonical payloads after the regen probe.

## Verification

Representative exact commands (PowerShell, from `C:\dgps4-a48\repo` unless
noted):

```powershell
# Tool pins
(Get-FileHash C:\dgps4-cache\tools\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffmpeg.exe -Algorithm SHA256).Hash
# ED8F66CB877087A96F5BBB40A2944F0E764F2AD8870D5CB647360D912E62BC07
(Get-FileHash C:\dgps4-cache\tools\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffprobe.exe -Algorithm SHA256).Hash
# DF0199F606FAA88E9AD192732A7C3987ACFB647663534C297772E17730611A08

# Fresh original extraction (85 movies)
python tools\video\extract_videos.py --out-dir C:\dgps4-a48\work\par09\orig_fresh --manifest C:\dgps4-a48\work\par09\orig_fresh_manifest.json --ffmpeg <ffmpeg> --ffprobe <ffprobe>
# extracted=85 bytes=484012981; manifest 402142 B

# Independent P09-A/B/E + fix-tree check -> 18/18 PASS
python tools\ps4\par09\agent48\verify_par09_independent.py --repo C:\dgps4-a48\repo --orig-dir C:\dgps4-a48\work\par09\orig_fresh --orig-manifest C:\dgps4-a48\work\par09\orig_fresh_manifest.json --prepared-dir C:\dgps4-a48\work\par09\canon\movies --candidate-manifest C:\dgps4-a48\work\par09\cand_manifest_370f53cf.json --owner-e C:\dgps4-a48\work\par09\owner_row_e.json --fix09-tree C:\dgps4-a48\work\wt_fix09 --stale-manifest C:\dgps4-a48\work\par09\stale_manifest_main_1df0c144.json --ffmpeg <ffmpeg> --ffprobe <ffprobe> --work-dir C:\dgps4-a48\work\par09\run48 --out C:\dgps4-a48\repo\reports\evidence\par09\agent48\p09_agent48_independent.json --jobs 4
# checks_total=18 checks_passed=18 checks_failed=0 verdict=PASS wall=127.64s

# fix09 worktree + asset tests (canonical cache payloads present)
git worktree add --detach C:\dgps4-a48\work\wt_fix09 origin/agent-1/fix09
cd C:\dgps4-a48\work\wt_fix09
python -m pytest tests\assets\test_build_movie_pack.py -q
# 15 passed, 33 subtests passed

# fix09 default-cache verify-only -> rc=0, 85/85
python tools\ps4\build_movie_pack.py --verify-only --policy uniform720 --manifest analysis\video\prepared_movies_manifest.json --fragment analysis\video\video_fragment_uniform720.json --source-dir C:\dgps4-a48\work\par09\orig_fresh --ffmpeg <ffmpeg> --ffprobe <ffprobe> --jobs 2

# fix09 canonical staged layout (manifest in movies/) -> rc=1
python tools\ps4\build_movie_pack.py --verify-only --policy uniform720 --out-dir C:\dgps4-a48\work\par09\stage_layout48\uroot --manifest analysis\video\prepared_movies_manifest.json --fragment analysis\video\video_fragment_uniform720.json --source-manifest analysis\video\extracted_manifest.json --source-dir C:\dgps4-a48\work\par09\orig_fresh --ffmpeg <ffmpeg> --ffprobe <ffprobe> --jobs 2
# ERROR: unexpected files in ...\uroot\movies: ['prepared_movies_manifest.json']

# fix09 stale-manifest negative control -> rc=1, 66 errors (policy/output.out_dir/per-movie)
python tools\ps4\build_movie_pack.py --verify-only --policy uniform720 --out-dir C:\dgps4-a48\work\par09\stale_test48\out --manifest C:\dgps4-a48\work\par09\stale_manifest_main_1df0c144.json --fragment C:\dgps4-a48\work\par09\stale_fragment_main.json --source-manifest analysis\video\extracted_manifest.json --source-dir C:\dgps4-a48\work\par09\orig_fresh --ffmpeg <ffmpeg> --ffprobe <ffprobe> --jobs 2

# fix09 runtime tests standalone build + run -> rc=1, checks=6694 failures=73
cmake -G Ninja -S C:\dgps4-a48\work\wt_fix09\tests\runtime -B C:\dgps4-a48\work\build_fix09_runtime -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++
cmake --build C:\dgps4-a48\work\build_fix09_runtime --target dg_runtime_tests
& C:\dgps4-a48\work\build_fix09_runtime\dg_runtime_tests.exe

# fix09 full uniform720 regen on this host (pinned ffmpeg + pinned generated_utc)
python tools\ps4\prepare_movies.py --policy uniform720 --source-manifest analysis\video\extracted_manifest.json --source-dir C:\dgps4-a48\work\par09\orig_fresh --out-dir C:/dgps4-cache/analysis/video_prepared_720 --output-manifest C:\dgps4-a48\work\par09\regen48\prepared_manifest_regen.json --generated-utc 2026-12-31T23:57:58Z --ffmpeg <ffmpeg> --ffprobe <ffprobe> --jobs 6 --x264-threads 1
# rc=0 outputs=85 passed=85 escalated=0 output=118386056 digest=a24bbf3f... manifest 292018 B 49d5abeb...
```

Notes/limitations:

- P09-C host playback (`par09_playback.py`) and P09-D full canonical PKG
  validation were not re-executed end-to-end on this RDP (no canonical PKG
  staged); their owner/agent-28/agent-13/agent-30/agent-54 evidence is
  referenced, and my independent checks cover P09-A/B/E plus backend binary
  symbols and fix09's manifest/fragment/staged-layout behavior.
- `fix09` owner/helpers may push newer commits than `28aa3efd`; this review
  pins the commit present on `origin/agent-1/fix09` at
  2027-01-01T04:16:22Z (`28aa3efd`).

## Handoff / Next steps

- Owner `agent-1` / `fix09`: (a) update `tests/runtime/runtime_tests.cpp`
  pins and mutation fixtures for canonical `370f53cf` pretty CRLF manifest
  (73 failures reproducible); (b) make `validate_prepared_manifest` accept the
  canonical staged layout (`movies/prepared_movies_manifest.json`) or define
  the allowed manifest location, and derive/accept fragment `source_root`
  independently of `--out-dir` so staged-uroot `--verify-only` can pass;
  (c) if bit-identical canonical regeneration is required, pin
  `summary.wall_seconds`/omit it from comparison and document host-dependent
  x264 output (Intel Xeon 8573C hosts reproduce `a670e088`; this AMD EPYC
  7763 host produces `a24bbf3f` with the same pinned FFmpeg 9.1 and
  deterministic on-host movie-12 re-encode); add a negative test for
  cross-host regen or a canonical-payload verify-only path.
- Integrator: fix09's manifest/fragment/asset-test fixes resolve P09-A M1
  when merged; M2 (staged layout) and runtime-test regression remain until
  addressed. Main (`c51e2131`) still carries stale `1df0c144...` and
  `326d39c7...`.
- Parity owner `agent-4`: P09-A/B/E independently PASS; P09-C canonical
  package `c1d9a22a` software decode remains BLOCKED (OpenH264 OFF) and
  console playback PENDING; a rebuilt canonical PKG with OpenH264 (fix05
  build closure) and PS4 hardware run are still required for a PS4 PASS.
