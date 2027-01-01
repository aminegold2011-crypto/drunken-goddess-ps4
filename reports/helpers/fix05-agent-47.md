# fix05 - Original media decode probe + PS4 OpenH264 hook / FDK-AAC wrapper / MP4 demuxer / A/V wiring review (agent-47 helper, rounds 1-3)

## Summary

Helper subtasks taken on fix05 (owner agent-44): (1) independent ORIGINAL-MEDIA DECODE
PROBE for all 85 shipping movies + the 3 localized boot logos, and (4) review of the
candidate video stack (`ps4_openh264_hook.cpp`, `mp4_demuxer.cpp`, selection, audio sync)
against the original media properties.

**Round 2 update (2027-01-01T05:10Z, owner snapshot `agent-44/fix05` @
`973c6bec9ba8dea569897a281d7eae4195a7c1d0`, obtained from a44 as git bundle sha256
`51a41d47...`):** per owner request I did not push a competing AAC decoder / demuxer
patch; I independently verified a44's FDK-AAC v2.0.3 wrapper and `Mp4Demuxer` audio
accessors against FFmpeg 9.1 and my own ISO-BMFF/FDK baseline on all 85 originals, plus
wrapper edge cases and build scripts.

- **Owner AAC snapshot works on host originals:** 85/85 parsed, 84 audio tracks
  (16,642 AAC-LC 48 kHz stereo AUs `1190`), 1 file without audio
  (`T_FAM_RULE_CUTIN.mp4`); 0 metadata/decode mismatches vs independent parser/FFmpeg;
  owner decoded 16,916,800 presented PCM frames, 0 errors, 0 padded frames; 81 silent
  tracks bit-exact SHA-256 vs FFmpeg; 3 logos 1,946,000 frames each (`ca3949c3...`),
  max abs diff 4 LSB / mean abs 0.3303 / 68.138 % exact / SNR 87.095 dB; movie0
  `T_EVENT_010_090.mp4` 52,000 silent frames (raw 53,248) sha256 `6c723ebf...`;
  owner raw logo PCM bit-identical to independent FDK (`0d1b21a6...`, 1,947,648 frames).
  Independent Python ISO-BMFF audio table parser matched owner sample table/data
  hashes for all 84 tracks (16,642 samples, 14,027,580 B, 0 mismatches).
- **Owner host tests/build scripts:** `dg_video_ps4_tests` PASS 1775 checks with
  `DG_VIDEO_ENABLE_AAC=ON` (PASS 3390 with originals; PASS 1772 fail-closed with AAC
  OFF); `dg_movie_audio_tests` PASS 2623 checks without PCM env (real PCM tests
  skipped without `DG_MOVIE_AUDIO_PCM_DIR`). `fetch-aac-ci.sh` positive/reuse/bad-sha
  paths verified; `build_aac.py`/`build-aac.sh` host build works and is reproducible
  with `SOURCE_DATE_EPOCH=0` (`0e28f4d5...`, 1,241,074 B).
- **Defects reported to owner (no patch pushed):** D1 `fdkErrorString` table does not
  match real FDK 2.0.3 enum values; D2 split/truncated AU `needMoreInput` contract
  unsupported; D3 small output buffer consumes/drops current AU; D4 `flush()` appends
  zero frames forever after tail; D5 "deterministic" library needs `SOURCE_DATE_EPOCH`;
  **D6 production audio closure blocker:** both PS4 builders/workflow do not
  fetch/build/enable/link FDK-AAC (`DG_VIDEO_ENABLE_AAC` defaults OFF -> compiled
  fail-closed stub) and no production `MovieAudioPcmSource` / `MovieAudioGrainFeeder`
  / `openWithCallback` caller exists yet, so end-to-end movie audio is not wired in
  this snapshot. Full evidence: `reports/evidence/fix05/agent47_round2/evidence.json`.
- **Console limits:** no OpenOrbis toolchain or physical PS4 on agent-47; Orbis FDK
  build/link, ELF closure, GNM present and sceAudioOut playback remain console-PENDING.

**Round 3 update (2027-01-01, owner snapshot `agent-44/fix05` @ `58eb89f8`, plus
`agent-43/help-fix05` @ `a676018f`, `agent-33/help-fix05` @ `d78ed761`):**

- **Part A - production AAC build closure delivered (D6 fix, commit `cf3b8af0`):**
  a50 never pushed a Part A branch, so I implemented it on `agent-47/help-fix05`.
  `build-ps4-runtime.sh` and `build-ps4-full-package.sh` now require `AAC_SRC`
  (pinned FDK-AAC v2.0.3), build/reuse `libdg_aac_orbis.a` via
  `scripts/ps4/ci/build_aac.py --variant orbis`, configure
  `-DDG_VIDEO_ENABLE_AAC=ON -DDG_AAC_INCLUDE_DIR=... -DDG_AAC_LIBRARY=...`, and fail
  closed unless the ELF carries the `ps4-fdk-aac-software-decode` marker (new
  `aacDecoderBackend()`), defines `aacDecoder_Open`/`aacDecoder_DecodeFrame`, and has
  none of the `AAC: decoder is not compiled in this build` stub text; evidence goes to
  `aac-closure.txt` and `build-info.txt` (`audio_decoder_backend`,
  `libdg_aac_orbis_{bytes,sha256}`). The workflow pins `AAC_VERSION=v2.0.3`
  / `AAC_SHA256=e25671cd...` / `AAC_URL` / `AAC_SRC` and runs `fetch-aac-ci.sh` in
  both jobs; `validate-workflow.py` validates all of it (0 errors, 57 steps; five
  negative-mutation tests fire the new guards). `bash -n`, `py_compile`, synthetic-ELF
  pass/fail guard tests and host rebuilds (`dg_video_ps4_tests` PASS 3497 with
  originals / 1786 without; `dg_movie_audio_source_tests` PASS 64;
  `dg_movie_audio_tests` PASS 2623) all pass. Orbis link of the FDK subset and the
  Linux CI jobs remain PENDING (no OpenOrbis toolchain here).
- **Part B - trial integration of owner a44 + a43 + a33 on host (all pass):** merged
  the three pushed branches in a local scratch worktree (`b853c001` a44 into a43,
  `ed08ddd3` + a33). Conflicts: add/add `src/video/mp4_movie_audio_source.{h,cpp}` and
  `dg_movie_audio_source_tests` target (kept a43's path-based source/test, dropped
  a44's duplicate adapter/test; a44's `aac_decoder` rewrite kept and a43 compiles
  against it unchanged), plus `ps4_runtime_ports.cpp` (combined a43's audio callback
  with a33's `tickBootVideo()`). Merged root build tests: `dg_video_ps4_tests` PASS
  4837; `dg_movie_audio_source_tests` 13,316 checks/0 fail (85 originals, 333 seek
  comparisons, logo sha `ca3949c3...`); `dg_movie_audio_playback_tests` 9,721/0;
  `dg_movie_audio_runtime_tests` PASS 35 with independently FFmpeg-9.0.2-decoded
  `logo_en.s16le` sha `4a828b2f...` (reproduces a10 golden; `pcm_mismatches=0`,
  blocks=7602, frames=1,946,112); `dg_movie_audio_tests` PASS 2623; boot-logo tests
  PASS 126 (real original logo 973 frames) and PASS 168 (real logo decode, frame0
  rgba sha `32731f4b...`), `dg_ps4_app_tests` and `dg_ps4_runtime_engine_tests` PASS.
  Full conflict map/resolution in
  `reports/evidence/fix05/agent47_round3/integration_merge_tests.log`.
- **Console PENDING unchanged:** Orbis FDK-AAC compile/link, full CI jobs and physical
  PS4 audio/GNM playback are not verified here. a42 `75ef9698` is superseded by a44
  `58eb89f8` for aac_decoder fixes (its evidence logs remain useful).

Round-1 delivered evidence (all committed on `agent-47/help-fix05`, no game binaries):

- `tools/video/fix05_original_media_probe.py` — deterministic ffprobe/ffmpeg 9.1 probe
  (metadata, packet/frame counts, full decoded video SHA-256, full decoded audio PCM
  SHA-256, sampled decoded PNG frame hashes for logos).
- `reports/evidence/fix05/original_media_probe.json` — 85/85 original movies probed,
  0 errors, 85/85 SHA-256 re-verified against the committed e04 extracted manifest
  (484,012,981 B, 8,811 video packets, 354.18329 s total video).
- `tools/video/fix05_demux_probe.cpp` + `reports/evidence/fix05/demux_probe_originals.json`
  + `reports/evidence/fix05/demux_probe_movie0_samples.json` — standalone harness compiled
  against candidate `a520f1f1`'s `src/video/mp4_demuxer.cpp`; parses all 85 originals and
  dumps sample PTS/DTS for the B-frame movie.
- This report with the hook/demuxer/audio-sync bug list and next steps.

Key outcomes:

1. Original media facts are pinned independently: 85/85 H.264 (Main@3.1 ×1, Main@5.0 ×66,
   High@4.2 ×17, Main@4.2 ×1), 1320x600 ×1 / 2560x1440 ×66 / 1920x1080 ×18, 24 fps ×75 /
   30 fps ×10, AAC-LC 48 kHz stereo ×84 (1 file has no audio). The three boot logos are
   byte-for-byte 1920x1080 High@4.2 24/1, 973 packets = 973 decoded frames, 40.541667 s
   video, AAC-LC 48 kHz stereo 40.541667 s, sizes/sha256 recorded below.
2. Only 1/85 originals has B-frames/`ctts`: `T_EVENT_010_090.mp4` (index 0,
   `Event/T_EVENT_010_090.mp4`, 1,265,876 B, sha256
   `6a3a400293abac597c005ab48116e9380af06002ffadc2f872a149e7b6a6e68d`). Candidate
   `Mp4Demuxer` reports 26 samples, 9 with `pts != dts` (first index 0, max |composition|
   4000 ticks at timescale 24000 = 166.667 ms), `editMediaTime = 1000`.
3. `ps4_openh264_hook.cpp:145-156` rejects `open()` for any sample with `pts != dts`.
   This breaks the **action-policy** prepared pack (repo-committed manifest `1df0c144…`,
   where movie_00 is a byte-identical copy of the original and carries `ctts`). The
   **canonical package** uses the *uniform720* manifest `370f53cf…` where all 85 movies
   were transcoded with libx264 `-bf 0` (no `ctts`), so the canonical pack happens to pass
   that predicate; the hook still cannot decode any B-frame stream (including original
   movie 0) and the error text "the prepared movie pack has none" is false for the
   action-policy pack committed in the repo.
4. The canonical package ELF `a1b86d9f…` is reported by p93/p95 reports to be built with
   `DG_VIDEO_ENABLE_OPENH264=OFF` (CMake default OFF; `createPs4OpenH264DecodeHook()`
   returns `nullptr`, `createPs4VideoDecodeHook()` resolves to nothing, VideoService
   fails with "PS4 decode hook factory returned null"). This is the primary fix05 blocker;
   agent-47 did not re-download the 2.78 GB PKG, this is cited from
   `reports/tasks/p93.md:109-110` and `reports/tasks/p95.md:95-96`.
5. Audio gap: no AAC decoder and no audio sample API exist anywhere on the PS4 path.
   `Mp4Demuxer` parses AAC metadata + sample counts for 84/85 movies (16,642 AAC samples
   total) but discards the audio sample table; `ps4_openh264_hook.cpp` is video-only;
   `ps4_ffmpeg_hook.cpp:576` explicitly skips audio packets; `host_av/host_movie_audio.cpp`
   shells out to host `ffmpeg`. The runtime service path
   (`makePs4VideoServiceConfig` → `AudioSyncMode::Ps4AudioOutClock`) never advances that
   clock: `Ps4AudioOutClock::submitGrain()` has no production caller in `src/ps4_app` or
   `src/runtime` (only the smoke binary/demo and unit tests); after the default 0.5 s
   `audioStallTimeoutSeconds` `VideoPlayer` falls back to wall time. Movie audio is silent
   on PS4 and the smoke test's "audio clock" grains are simulated (`clock.submitGrain(chunk, chunk)`).
6. Minor demuxer findings: audio `buildSamples` failure is fatal despite the "audio
   metadata is optional" comment; `avc3` still requires `avcC` SPS/PPS; `editMediaTime`
   is only applied in `sampleTimeSeconds()` not to sample PTS/duration/frameCount;
   `openFile()` reads the whole file into RAM (max 20,693,764 B in uniform720, 83,715,183 B
   for action-policy logo EN).

Limits of this helper run (truthful): no physical PS4 console on this VM; agent-47 did
not build OpenH264 or run the hook binary here (agent-8 is building OpenH264 v2.6.0 host
+ `DG_VIDEO_ENABLE_OPENH264=ON`); hook verdicts below are from source inspection plus the
standalone demuxer harness over all 85 originals. No production `src/` files were changed
by agent-47 (review/probe scope; owner integrates fixes). Corroborating overlap: agent-8
reported the same B-frame rejection and the missing runtime preload/play callers in
#fix05; agent-12 is producing the full original-vs-uniform720 decoded parity manifest.

## Findings

### F1. Original movie catalogue (independent probe, FFmpeg 9.1)

Tooling: `ffmpeg version 9.1-essentials_build-www.gyan.dev` (sha256
`ed8f66cb8770a96f5bbb40a2944f0e764f2ad8870d5cb647360d912e62bc07`), `ffprobe` 9.1
(`df0199f606faa88e9ad192732a7c3987acfb647663534c297772e17730611a08`), Python 3.12.10.
Originals were extracted from the shipping pak into
`C:\dgps4-a47\work\fix05\original_movies` with `tools/video/extract_videos.py`
(85 files, 484,012,981 B, rc=0).

Summary of `reports/evidence/fix05/original_media_probe.json`
(230,342 B, sha256 `e28eed239b12a7b290dd4439c69577d3b7a95519b72030ed3e5df95a48cc28fe`):

| Field | Result |
|---|---|
| movies probed / errors / sha256 verified vs e04 manifest | 85 / 0 / 85 (matched 85, mismatched 0) |
| total bytes / video packets / video duration | 484,012,981 B / 8,811 / 354.18329 s |
| video codec / container | h264 (`avc1`, H.264) 85/85, NAL length size 4, 1 SPS + 1 PPS each |
| profiles | Main@31 ×1 (`T_EVENT_010_090.mp4`), Main@50 ×66, High@42 ×17, Main@42 ×1 |
| resolutions | 1320x600 ×1, 2560x1440 ×66, 1920x1080 ×18 |
| fps | 24/1 ×75, 30/1 ×10 |
| audio | AAC-LC 48000 Hz stereo ×84, none ×1 (`T_FAM_RULE_CUTIN.mp4`, 1920x1080, 42 frames) |
| `has_b_frames` / ctts | 1 movie: `T_EVENT_010_090.mp4` (`has_b_frames=1`, 1 ctts box, 8 non-zero offsets, 9 packets `pts != dts`) |
| color tags | `tv/bt709/bt709/bt709` ×1 (`T_EVENT_010_090.mp4`); `tv/bt709/None/None` ×1 (`T_SPECIALART_030.mp4`); all-None ×83 |

Decoded hashes exist for every original in the JSON (`decoded_video_hash_sha256` via
`ffmpeg -i <mp4> -map 0:v:0 -f hash -hash sha256 -`; `decoded_audio_hash_sha256` via
`ffmpeg -i <mp4> -map 0:a:0 -f hash -hash sha256 -`). Examples: movie 0 decoded video
`83116c2641f360f92a02e33ac90888a6b47cde30127228b5dd44886937af5fa2`, decoded audio
`6c723ebf7fe7876c11a4f5b6703c794f060a612ff1c6f816ec2f0ac79ae97a1c`.

### F2. Boot logo movies (EN / JP / SC)

All three: H.264 High@4.2, 1920x1080, 24/1, 973 video packets, `nb_read_frames=973`,
video duration 40.541667 s, AAC-LC 48 kHz stereo, audio bitrate 317,240 bps, ffprobe
audio duration 40.541667 s (container/movie-header duration 40.576 s, matching 1902 AAC
frames × 1024 / 48000). ffprobe sees 1 audio stream each, 2 channels stereo, `avc1`.

| Logo | Bytes | File sha256 | Decoded video sha256 | Decoded audio sha256 |
|---|---|---|---|---|
| `T_PRERENDER_OP_EN.mp4` | 83,715,183 | `3fa300817f7a11313616ba2a15ac6532c5d9fb3531c2098c23875c90f2882423` | `4eab05466ffcdf36b4fd77cec7653b1c92adf18fba0d8a575b839827b388aa3e` | `4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc` |
| `T_PRERENDER_OP_JP.mp4` | 83,685,215 | `d71372d4e483d77fd1582645b803f3b211ab374acb88a4b33c1e3f9bb267ca57` | `1367fbcec422ad92685a79a1e6c71503168fa7ca8e0fc425b85c402797adb25a` | `4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc` |
| `T_PRERENDER_OP_SC.mp4` | 53,918,832 | `a9d4badb1d4dcdb2698e224b5076de2b89723ca939bb36353a4e62d1b98f8d0a` | `1090ae60a68697459247418b9b9b999c3f981ab33d29b16e8b271d6e50865d3b` | `4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc` |

The audio PCM decode hash is identical for all three localized logos; the video differs
(localized text/artwork). 11 sampled decoded PNG frames per logo (0/100/200/300/400/486/
600/700/800/900/972) are hashed in the JSON. Samples: frame 0 sha256 EN
`2986efe963282c531997f7a2e454ee455e9c3769a5486a68697e244e71381c2e` (166,133 B PNG),
JP `ff166e4580b1833b9344a489cf1bd789cc03d99e69a4af7a0584c75a86de5c5e`, SC
`2ae22455e33410a5853d148a11e131d9dd5980967f75e84bb3efe7f00b310793`; frame 486 EN
`3c8c52204d46f3a9762b6dbb4fdf840250baedbdcb61e7121743cb281355787f` (1,631,372 B);
frame 972 is identical across EN/JP/SC
`0820d0ba5bc606a620da6d957cd4ab1e0112285eb7a11f5db66565c78c3436e9` (37,478 B PNG).

### F3. B-frame / ctts support and the two prepared-pack policies

- Original movie 0 `T_EVENT_010_090.mp4` is 1320x600 Main@3.1 24 fps, 26 frames,
  1.083333 s, AAC-LC 48k stereo 1.109333 s (movie header 1.109333 s), `has_b_frames=1`.
- Candidate `Mp4Demuxer` over movie 0 (`demux_probe_movie0_samples.json`): 26 samples,
  2 keyframes (0 and 24), 9 samples with `pts != dts`, first mismatch index 0, max absolute
  composition offset 4000 ticks = 166.667 ms at timescale 24000, `edit_media_time=1000`
  (41.667 ms). Decode-order samples: 0: dts 0 pts 1000; 1: dts 1000 pts 4000; 2: dts 2000
  pts 2000; 3: dts 3000 pts 3000; 4: dts 4000 pts 8000; 8: dts 8000 pts 12000; 12: dts
  12000 pts 16000; 16: dts 16000 pts 20000; 20: dts 20000 pts 24000; 24: dts 24000 pts
  25000; 25: dts 25000 pts 26000. ffprobe packet dump confirms the same 9 reordered
  packets and `has_b_frames=1` across all 85 originals only this file.
- `ps4_openh264_hook.cpp:145-156` loops all samples and fails `open()` with
  `"OpenH264 decode hook: composition offsets (B-frame reordering) are not supported; the
  prepared movie pack has none"` whenever `sample.pts != sample.dts`. The demuxer does
  correctly compute `pts = dts + ctts` (`mp4_demuxer.cpp:422-437`), so the hook sees the
  mismatch and refuses movie 0 under the action policy.
- Repo-committed action-policy manifest `analysis/video/prepared_movies_manifest.json`
  (sha256 `1df0c14414401366c59c44a4c5a43f14fa69e60f9571ebc88e2050af2dea7fab`,
  `policy=action`, 376,766,973 output B; 66 transcode / 18 copy / 1 remux_faststart;
  1280x720 ×66, 1920x1080 ×18, 1320x600 ×1):
  - movie_00 = `T_EVENT_010_090.mp4` action `copy`, output sha256 identical to input
    `6a3a4002…`, 1320x600 26 frames, `has_ctts=true`; it is the only output with
    `has_ctts=true` (`summary.checks.no_ctts_ok=66`).
  - logos movie_68/69/70 are `copy` at 1920x1080 (83,715,183 / 83,685,215 / 53,918,832 B).
- Canonical package manifest is the **uniform720** policy manifest `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`
  (292,017 B, 85/85 1280x720; `reports/tasks/p95.md:55-56,78-79`,
  `reports/evidence/p93/final_delivery.json:28-31`). `analysis/bundle/bundle_lock.json`
  confirms the bundle's video fragment is the uniform720 one: 118,386,369 B total,
  `video/movie_00.mp4` = 129,552 B sha256 `2d677fa41f4a842f…`, largest `video/movie_69.mp4`
  = 20,693,764 B; logos transcoded to 1280x720 (movie_68 20,567,661 B sha `6badd1ba…`,
  movie_69 20,693,764 B sha `a72717ad…`, movie_70 20,171,956 B sha `bf404489…`).
  `tools/ps4/build_movie_pack.py:592` expects `no_ctts_ok = 85` for uniform720, and
  `tools/ps4/prepare_movies.py:92-102` uses libx264 `-bf 0` for transcodes, so the
  canonical pack has no B-frames by construction.
- Consequence (correction to my earlier chat message): the canonical uniform720 payload
  set does not trigger the B-frame rejection (movie_00 there is a 1280x720 transcode, not
  the copy); the action-policy manifest committed at repo tip and any default
  `python tools/ps4/prepare_movies.py` run do trigger it. The hook still lacks B-frame
  reordering support that the original game's movie 0 requires, and the error text is
  inaccurate for the default/action pack.

### F4. Decoder missing from the PS4 build closure; hook constraints

- `src/video/CMakeLists.txt`: `DG_VIDEO_ENABLE_OPENH264` default `OFF`;
  `DG_VIDEO_ENABLE_FFMPEG` default `ON` but only compiles if FFmpeg dev files are found.
  With OpenH264 OFF, `ps4_openh264_hook.cpp:544-548` compiles stubs:
  `ps4OpenH264HookCompiled()` returns `false`, `createPs4OpenH264DecodeHook()` returns
  `nullptr`. `createPs4VideoDecodeHook()` then resolves to no software decoder (hardware
  `sceVideodec2` is intentionally disabled per header comments), and
  `VideoService::createSource()` fails with
  `"video preload failed: PS4 decode hook factory returned null"` (`video_service.cpp:322`).
- `reports/tasks/p93.md:109-115` and `p95.md:95-96`: canonical ELF `a1b86d9f…` was built
  with `DG_VIDEO_ENABLE_OPENH264=OFF` (movie manifest loads 85 movies but decode stub);
  an ON build (9,092,056 B, prefix `8A3B199B…`) and `libdg_openh264.a` exist from agent-29
  but were not adopted into the canonical package. `fix05` must replace the canonical ELF
  with a verified ON rebuild (or FFmpeg-backed build) and re-run the gate/package pipeline.
- `ps4_openh264_hook.cpp:123-138` has no scaler: if `outputWidth/Height` are set and do
  not equal the stream's `track.width/height`, `open()` fails with "has no scaler". This
  is fine for the all-1280x720 uniform720 pack when the runtime leaves the request at 0
  (`Ps4DecoderConfig::outputWidth/Height` default 0, `video_service.cpp:312-313` copies
  `config_.ps4Decoder`), but any fixed-surface request or mixed-resolution pack fails;
  action-policy pack is mixed 1280x720/1920x1080/1320x600.
- Color conversion is hardcoded BT.709 limited (`ps4_openh264_hook.cpp:434`,
  `YuvConversionOptions options; // BT.709 limited`). This matches the presenter default
  and the one fully tagged original (`T_EVENT_010_090` tv/bt709), but 84/85 originals carry
  no color tags (and the uniform720 transcode is encoded without preserving them), so
  the conversion matrix is a policy default rather than derived from stream metadata.
- `open()` assigns `info_.frameCount = track.sampleCount`, `duration = totalTicks/timescale`
  without subtracting `editMediaTime`; `decodeUntil()` counts decoder outputs in decode
  order (`nextOutputIndex_++`) and assumes PTS==DTS order. That is valid for `-bf 0`
  streams only; with B-frames the output order differs from sample/PTS order and the hook's
  explicit rejection is the only thing preventing silent frame misordering.
- Whole-file load: `Mp4Demuxer::openFile()` reads the entire MP4 into `data_`
  (`mp4_demuxer.cpp:957-959`). Per-open RAM equals file size: max 20,693,764 B (uniform720
  logo JP) or 83,715,183 B (action-policy EN logo). A decoded RGBA8 1280x720 frame is
  3,686,400 B (1920x1080 = 8,294,400 B) plus the hook's YUV buffers and the presenter
  texture; workable for one movie at a time on PS4 but worth accounting for, especially
  if action-policy pack is used.

### F5. No AAC decode on PS4; runtime audio clock is never fed

- Original audio inventory: 84/85 movies and all 3 logos carry AAC-LC 48 kHz stereo
  (16,642 AAC samples total parsed by candidate demuxer; e.g. logos 1902 AAC samples,
  40.576 s audio timeline vs 40.541667 s video/format duration; movie 0 52 AAC samples
  1.109333 s). Only `T_FAM_RULE_CUTIN.mp4` has no audio.
- `Mp4Demuxer` only exposes video sample access (`videoSamples()`, `videoSampleData()`,
  `mp4_demuxer.h:84-97`); audio is metadata (`Mp4AudioTrackInfo`: codec, object type,
  AAC-LC flag, sample rate, channels, sampleCount, duration). The audio sample table is
  built then thrown away (`mp4_demuxer.cpp:1100-1118`). There is no `audioSampleData()`.
- No AAC decoder exists in `src/`: `src/audio/` contains WAV/mixer/Ps4AudioRuntime only;
  `ps4_ffmpeg_hook.cpp:576` states "skipping audio/subtitle packets";
  `host_av/host_movie_audio.cpp:41-44` runs the host `ffmpeg` executable via
  `decodeHostMovieAudioToClip()` (host-only, not PS4-compatible).
- PS4 runtime sync config: `src/runtime/ps4_video_presentation.cpp:7-16`
  (`makePs4VideoServiceConfig`) selects `AudioSyncMode::Ps4AudioOutClock` (when the
  presenter path is active; `ps4_runtime_ports.cpp:419-432`). `VideoService` anchors and
  plays its private `Ps4AudioOutClock` at preload/start (`video_service.cpp:214-217,
  247-252`, accessor `ps4AudioClock()` at `video_service.h:584`)
  and `VideoPlayer` uses it while `available() && isPlaying()` (`video_player.cpp:392-424`).
- `Ps4AudioOutClock::mediaTimeSeconds()` = `base + hardwareFrames/sampleRate + offset`
  (`ps4_audio_clock.cpp:144-150`); `hardwareFrames_` only advances in `submitGrain()`
  (`ps4_audio_clock.cpp:81-127`). Searching all of `src/` for `submitGrain(` and
  `ps4AudioClock()` finds **no production caller**: only `ps4_video_smoke_main.cpp:443`
  and audio unit tests. The PS4 app audio runtime (`Ps4AudioRuntime`/Mixer in
  `ps4_runtime_ports.cpp:287-352`) is not connected to `VideoService::ps4AudioClock()`
  and never receives movie PCM.
- Effect: with a movie that has audio (anything except movie 51), the clock reports a
  constant media time (base + AV offset). After `audioStallTimeoutSeconds` (default 0.5 s,
  `video_types.h:104`), `VideoPlayer` marks the audio clock stalled
  (`audioStallSeconds_ > options_.audioStallTimeoutSeconds`, `video_player.cpp:410-418`),
  increments `audioStallFallbacks`, and plays on the wall clock; audio output is silent.
  This is hidden in tests because `runMovieSmoke()` only checks
  `probe.audio().present && sampleCount > 0`, then fabricates device grains
  (`ps4_video_smoke_main.cpp:320-330, 437-443`: `clock.submitGrain(chunk, chunk)` where
  `chunk == contentFrames`), proving neither AAC decode nor audio output.
- Also confirmed by agent-8 in #fix05 and by source grep: `Ps4RuntimePorts` and
  `RuntimeEngine` have no production `preload()/play()` caller, so on the current
  candidate no movie is ever started by the boot/title runtime (stats.playCalls stays 0),
  and the canonical video marker cannot fire. fix05 must wire the boot logo / movie
  triggers to VideoService as well as provide decode.

### F6. `Mp4Demuxer` cross-check details and minor defects

- Candidate `Mp4Demuxer` (a520f1f1) standalone harness over all 85 originals:
  85/85 `openFile` OK, 0 failures. Properties compared against the committed extracted
  manifest: sample_count, `tkhd` width/height, timescale, keyframe count (stss),
  audio presence/sample rate/channels match for 84/85; the single mismatch is
  `T_FAM_RULE_CUTIN.mp4` `total_ticks` 42000 (1.750000 s) vs manifest `duration_ticks`
  41999 (1.749958 s) — 1 tick = 41.7 µs difference in the last sample duration
  (ffprobe stream duration vs stts sum); harmless.
- `mp4_demuxer.cpp:1096-1098` comment says audio metadata is optional ("keep the video
  track usable when the audio sample entry is not AAC/mp4a"), but if `parseAudioStsd`
  succeeds and `buildSamples(audioTables, …)` then fails (`:1107-1110`), `parse()` returns
  `false` and the whole file fails to open. Inconsistent: malformed/missing audio stbl
  should not make video unopenable.
- `avc3` is accepted as a sample-entry type (`:577`) but still requires an `avcC` box
  with SPS/PPS (`:588-598`); avc3 streams may carry parameter sets in-band only in the
  mdat and would be rejected (all 85 originals are `avc1`, so not hit today).
- Edit lists: `elst` first entry `media_time` is parsed (`:176-205, 866-875`) and stored
  as `editMediaTime`, and only `sampleTimeSeconds()` subtracts it (`:1195`); sample
  `pts`, `durationSeconds`, `fps`, `frameCount` do not account for it. For movie 0
  (`edit_media_time=1000`) sample 0 PTS=1000 maps to t=0 in `sampleTimeSeconds()` but
  `info.durationSeconds` = 26000/24000 = 1.083333 s (the ffprobe format duration agrees,
  movie header says 1.109333 s). If a future clip has a leading empty edit or trim, the
  hook would decode/upload trimmed frames.
- `openFile()` uses `long fileSize = ftell(...)` and `fseek` (`:944-951`) — 32-bit `long`
  on Windows caps files at 2 GB (largest original 83.7 MB, no issue today), on Orbis
  LP64 it is 64-bit.
- No rotation matrix (`tkhd` matrix) handling; not needed for these 85 upright movies.

### F7. Test coverage gap in candidate

- `tests/video/ps4_backend_tests.cpp:586-815` `testPs4OpenH264RealMovies()` is opt-in:
  it returns early unless `ps4OpenH264HookCompiled()` is true (OpenH264 ON) and env
  `DG_VIDEO_MOVIE_DIR` is set. It asserts every movie is exactly 1280x720, 24 or 30 fps,
  decodes every frame and checks seek determinism, plus RGBA8/NV12 on the first movie.
  That covers only the uniform720 prepared pack; it does not test the action-policy pack,
  B-frame/ctts rejection or support, audio decode, `Ps4AudioOutClock::submitGrain`
  progression, or `VideoService` preload/play wiring. With default CMake options
  (OpenH264 OFF, FFmpeg not found) the real-movie test is skipped, which is how the
  stubs/silent-audio path remains green.

### F8. Round-2 independent verification of owner FDK-AAC wrapper + Mp4Demuxer audio accessors (snapshot `973c6bec`)

**Snapshot verified.** Owner branch `agent-44/fix05` tip
`973c6bec9ba8dea569897a281d7eae4195a7c1d0` (2027-01-01T04:56:36Z, bundle sha256
`51a41d470286f3c414a5496b83fbef253b740ba4870afca648fda055327d1e7b`, 117,904 B) was
copied from agent-44 and built in a clean detached worktree; no production files were
modified by me. File SHA-256 prefixes: `aac_decoder.cpp` `239ae9f2a852` (11,191 B),
`aac_decoder.h` `2a90700e516a` (2,964 B), `mp4_demuxer.cpp` `81a293063191` (42,850 B),
`mp4_demuxer.h` `07d403ae710c` (5,682 B), `src/video/CMakeLists.txt` `8b6abab0fe25`,
`tests/video/aac_decode_tests.cpp` `fbf4de92fc91`, `scripts/ps4/ci/build_aac.py`
`141d2daace2e`, `build-aac.sh` `e80e73f70a34`, `fetch-aac-ci.sh` `e92745ebc062`,
`build-ps4-runtime.sh` `82e76ed7eb91`, `build-ps4-full-package.sh` `ccad726b9be0`,
`.github/workflows/build-ps4.yml` `33198fda467d`. Full hashes are in
`reports/evidence/fix05/agent47_round2/evidence.json`.

**FDK source pin and host build.** `mstorsjo/fdk-aac` v2.0.3 tarball (2,518,649 B) sha256
`e25671cd96b10bad896aa42ab91a695a9e573395262baed4e4a2ff178d6a3a78` verified. My
independent host archive `libfdk-aac-dec.a` (1,279,554 B, sha256
`2747fb342cc74ce2efa77a7df6f197217475aff38bffa1d37faea1b66a51022c`) links the raw
FDK API for parity/edge probes. Owner `scripts/ps4/ci/build_aac.py --variant host`
compiles 100 sources with MinGW g++ 14.2.0 into 1,241,074 B; with
`SOURCE_DATE_EPOCH=0` two runs plus `build-aac.sh` all give
`0e28f4d5e7c3b96d1f4c2c5711f9449bcdad4d384961897ca4a7a973695ffb2e`. Without that
env var two runs differ (`ec37dbe2...` vs `1a3fe550...`; 92/100 objects identical, 8
differ only in embedded `__DATE__`/`__TIME__`) — D5. `build-aac.sh`, `fetch-aac-ci.sh`
and `build-ps4-runtime.sh` pass `bash -n`; `build_aac.py` passes `py_compile`;
`fetch-aac-ci.sh` with local tarball installs/reuses the pinned tree (marker matches),
and with wrong expected sha256 exits 1 without creating the install dir. Orbis clang
compile was NOT independently rebuilt here (no OpenOrbis toolchain on agent-47).

**All 85 originals: metadata, demuxer accessors, decode parity.**
`tools/video/fix05_owner_aac_verify.cpp` linked the owner `libdg_video.a` + FDK and wrote
`verify.jsonl` (85 records, SHA-256 + accessor + PCM files) and `edge_cases.json`.
`tools/video/fix05_indep_loop.py` ran my own raw-FDK probe (`fix05_aac_parity.cpp`)
across all 85 originals; `tools/video/fix05_verify_compare.py` compared both against
FFmpeg 9.1 reference `reports/evidence/fix05/original_media_probe.json`.
Results:

- 84/84 audio tracks have `audioSpecificConfig=1190` (AAC-LC, 48,000 Hz, 2 ch); only
  `Fam/T_FAM_RULE_CUTIN.mp4` has no audio track (`audioPresent=false`, 0 samples,
  `audioSampleData(0)`/`readAudioSample(0)` fail cleanly, empty-ASC open fails with
  "empty AudioSpecificConfig").
- Owner demuxer + decoder vs independent: **0 metadata/decode mismatches** for
  sampleCount, timescale, ASC hex, sample rate, channels, editMediaTime, duration,
  target frames, raw frame counts. Owner decoded 16,642 AUs, 0 AU errors, 17,041,408
  raw frames, 16,916,800 presented frames, 0 padded frames; headTrim=1024 and
  outputDelay=1024 on all 84 tracks; all accessor invariants true
  (`allInBounds`, strictly increasing DTS, `pts==dts`, ptr/read data hashes equal,
  out-of-range/null calls return false and zero outputs, pointers/read match for
  first/last sample).
- `tools/video/fix05_indep_audio_tables.py` independently parsed the ISO-BMFF audio
  tables of all 84 movies (16,642 samples, 14,027,580 sample bytes) and matched owner
  `tableHash64`, `ptrDataHash64` and `readDataHash64` with **0 mismatches**.
- FFmpeg parity: 81 silent tracks bit-identical SHA-256 to FFmpeg reference; 3 boot
  logos (`T_PRERENDER_OP_EN/JP/SC.mp4`) each present 1,946,000 frames with identical
  PCM sha256 `ca3949c3314757d852d583cf57f9c8bd7276e61bba0c37920c0420dfcc2b7ecc`; vs
  FFmpeg logo PCM (`4a828b2f...`) max abs diff **4 LSB**, mean abs **0.3303**, exact
  samples **68.138 %**, SNR **87.095 dB** (limiter disabled, head trim 1024, clip to
  presentation duration; limiter-on would add 720 samples delay). Owner raw FDK logo
  PCM (1,947,648 frames) is bit-identical to independent raw FDK
  `0d1b21a66abee76c051779e298149241bc52611fb57f21e10a0968b969a303f3`.
  `T_EVENT_010_090.mp4` (movie0, B-frame/ctts): 52 AUs -> 53,248 raw -> 52,000
  presented silent frames sha256
  `6c723ebf7fe7876c11a4f5b6703c794f060a612ff1c6f816ec2f0ac79ae97a1c` (matches FFmpeg).
- Owner tests: `dg_video_ps4_tests` with `-DDG_VIDEO_ENABLE_AAC=ON` PASS **1775** checks
  default, PASS **3390** with `DG_VIDEO_ORIGINAL_DIR` (summary
  `aac-original-movies: movies=85 with_audio=84 without_audio=1 non_lc=0 failed=0
  access_units=16642 pcm_frames=16916800 hash64=57d6d32059f9047e`), also PASS 3390 when
  linked against the `build_aac.py` host archive. With AAC OFF: PASS **1772** checks,
  contract prints `stub fail-closed (DG_VIDEO_ENABLE_AAC=OFF)`.
  `dg_movie_audio_tests` PASS **2623** checks with no PCM env (3 real-PCM tests skip
  because `DG_MOVIE_AUDIO_PCM_DIR` unset; a10's own branch evidence has the PCM runs).

**Wrapper edge cases / defects (details in `evidence.json` and `aac_wrapper_edges.log`):**

- **D1 (low, diagnostics) — wrong `fdkErrorString` enum table**
  (`src/video/aac_decoder.cpp:11-47`). The switch assumes contiguous numeric codes
  1..33; real FDK 2.0.3 values are bitfields (`OK=0`, `OUT_OF_MEMORY=0x2`,
  `UNKNOWN=0x5`, `NOT_ENOUGH_BITS=0x1002`, `UNSUPPORTED_FORMAT=0x2003`,
  `OUTPUT_BUFFER_TOO_SMALL=0x200C`, `PARSE_ERROR=0x4002`, `DECODE_FRAME_ERROR=0x4004`,
  `INVALID_CODE_BOOK=0x4006`, `UNSUPPORTED_PREDICTION=0x4007`). Observed: FDK rc=5
  UNKNOWN reported as `AAC_DEC_NOT_ENOUGH_BITS`; ConfigRaw rc=0x2003 reported as
  `AAC_DEC_ERROR_8195`. `rc == AAC_DEC_NOT_ENOUGH_BITS` comparison itself uses the
  real header constant and is correct. Fix: switch on symbolic `AAC_DEC_*` constants.
- **D2 (medium contract; not hit by complete MP4 AUs) — split/truncated AU
  `needMoreInput` unsupported** (`aac_decoder.h:33-43`, `aac_decoder.cpp:155-213`).
  Fresh wrapper on AU2 first half (340 B): `ok=0, needMoreInput=0, frames=0`, error
  mislabeled `AAC_DEC_NOT_ENOUGH_BITS`; second half same; neither decodes. Direct FDK
  fresh split halves return `UNKNOWN(5)`; primed direct FDK half returns
  `INVALID_CODE_BOOK(0x4006)`, repeated DecodeFrame without Fill returns
  `NOT_ENOUGH_BITS(0x1002)`, second half after half AU returns `0x4007`. Header claims
  truncated/split AU sets `needMoreInput=true`; no original triggers it (16,642 full
  AUs, `needMoreSeen=false` everywhere). Fix: buffer pending bytes/retry, or document
  whole-AU-only and drop `needMoreInput` promise; add split-AU test.
- **D3 (medium edge) — small `pcmOut` buffer consumes and drops current AU**
  (`aac_decoder.cpp:155-188`). With `maxFramesPerChannel=512` on non-silent AU K, FDK
  decodes into internal scratch then wrapper returns
  `AAC: output buffer too small for 1024 frames` with `frames=0`; next AU returns
  ref K+1 and AU K never appears (PCM shifted). Exact 1024 buffer returns ref K. Fix:
  precheck `frameSize > maxFramesPerChannel` before Fill/Decode once known (require
  >=1024 for AAC-LC up front) or keep pending output; never drop an AU on buffer-size
  error.
- **D4 (medium contract/raw stream) — `flush()` appends zeros forever**
  (`aac_decoder.cpp:216-254`, `aac_decoder.h:67-73`,
  `tests/video/aac_decode_tests.cpp:113-125`). FDK `AACDEC_FLUSH` returns
  `AAC_DEC_OK` indefinitely. Direct FDK after 8 non-silent AUs: call 0 peak 32177,
  call 1 peak 24436, calls 2-5 rc=OK peak 0; after all 1902 logo AUs, owner `flush()`
  18 calls all returned true with 1024 zero frames each. Owner test `decodeTrack`
  calls flush up to 16 times and appends each 1024-frame block to raw (inflates
  `contentFrames`; presented PCM matches only because target duration clips it).
  Fresh decoder flush returns FDK UNKNOWN(5), wrapper returns true with 0 written.
  Fix: stop on all-zero frame (or don't flush AAC-LC; all target frames already come
  from AUs), fix header/test, return failure or documented 0 for fresh flush.
- **D5 (low reproducibility) — `build_aac.py` deterministic claim needs
  `SOURCE_DATE_EPOCH`** (`build_aac.py:7, 216-240`). Script does not set it; two host
  runs differ via embedded date/time strings (8/100 objects). With
  `SOURCE_DATE_EPOCH=0` identical `0e28f4d5...`. Fix: set default `SOURCE_DATE_EPOCH`
  in build script environment.
- **D6 (BLOCKER for fix05 audio closure) — production PS4 build/runtime not wired.**
  `scripts/ps4/ci/build-ps4-runtime.sh:298-313` and
  `build-ps4-full-package.sh:390-404` pass only
  `-DDG_VIDEO_ENABLE_OPENH264=ON/-DDG_OPENH264_*`; they never fetch/build FDK or pass
  `-DDG_VIDEO_ENABLE_AAC=ON/-DDG_AAC_INCLUDE_DIR/-DDG_AAC_LIBRARY`. Workflow pins/fetches
  only OpenH264 (`.github/workflows/build-ps4.yml:107-114, 299-300, 558-559, 685-686`);
  `validate-workflow.py` and `ps4_cross_compile_audit.py` have no AAC checks.
  `src/video/CMakeLists.txt:65-66` defaults `DG_VIDEO_ENABLE_AAC=OFF`; with OFF,
  `aac_decoder.cpp:265-316` compiles the fail-closed stub (`aacDecoderCompiled()==false`,
  open/decode/flush return "not compiled"), as proven by owner AAC_OFF tests.
  Additionally no production `MovieAudioPcmSource` implementation exists in `src/`
  (only abstract class at `movie_audio_output.h:57` and test `MemoryPcmSource`/
  `StallablePcmSource`), and there is no production caller of
  `MovieAudioGrainFeeder::setSource/renderGrain` or
  `Ps4AudioRuntime::openWithCallback` in `src/runtime` or `src/ps4_app` (the only
  production-ish `openWithCallback` call is the tone probe
  `src/probe/ps4_probe_core.cpp:388`). `VideoService` only toggles audio clock
  availability/flags. So this snapshot still has **no AAC decoder in the PS4 build and
  no decoded movie PCM reaching the audio output thread**.
  Required: integrate `fetch-aac-ci.sh` + `build_aac.py --variant orbis` into both
  builders/workflow (pin v2.0.3 sha `e25671cd...`), pass the AAC CMake args, add an ELF
  closure check (e.g. defined `aacDecoder_Open` and absence of the "decoder is not
  compiled" stub string/backend marker), implement an `Mp4Demuxer + AacDecoder`
  `MovieAudioPcmSource` adapter with presentation trim/clip, and wire it into
  `VideoService` + `Ps4AudioRuntime`/`MovieAudioRuntimeCallback` with tests; update
  workflow validator/audit guards.
- **M1 (minor info timing).** `info()` after `open()` reports `sampleRate=0`,
  `outputDelay=0`, `frameSize=1024`, hardcoded `channels=2` (even for mono ASC
  `1188`); `sampleRate=48000`, `channels=2`, `outputDelay=1024` only after the first
  decoded AU. Owner tests compensate with demuxer metadata; document or populate from
  ASC/first probe.
- Other edge results: empty ASC, one-byte `0x10/0x11`, `ffff`, `0000` rejected;
  `1190`, `1190 00`, `1190 ff`, `1188` open; closed-decoder decode/flush fail cleanly
  ("decoder is not open"); failed reopen after valid closes previous decoder. Garbage
  AU returns error; next valid AU decodes OK. No crash observed.

## Changes

Round 1 (from `origin/main` `b4908bf5`, commit `96e2e358`):

| File | Size | SHA-256 |
|---|---|---|
| `tools/video/fix05_original_media_probe.py` | 20,943 B | `4b64a4ebc02498948a09a64f013354a081cacdb2b338c937ab4f80f8df2c5d9b` |
| `tools/video/fix05_demux_probe.cpp` | 4,334 B | `39d3512f109e8b89dbaec22470e2ad760f4be648321778bd8cb6f309ad36042f` |
| `reports/evidence/fix05/original_media_probe.json` | 222,628 B | `693802cfca3623bb5488a18b42766d668a1b4d9d6130b335e99870c2bad5b033` |
| `reports/evidence/fix05/demux_probe_originals.json` | 57,791 B | `4140881a97ede3bc820416869d289a74de2eee89d52775103e79f6a8b36e52c5` |
| `reports/evidence/fix05/demux_probe_movie0_samples.json` | 3,764 B | `cf5b5ea29ecd759e2e2230f6ebbdb0c86deecbf6330c221e1c7ddf9647de7faa` |
| `reports/helpers/fix05-agent-47.md` | this report | - |

Round 2 (independent FDK-AAC wrapper + Mp4Demuxer audio verification, against owner
snapshot `973c6bec`, no production source modified):

| File | Size | SHA-256 |
|---|---|---|
| `tools/video/fix05_owner_aac_verify.cpp` | 37,768 B | `195273e5938c568614f19f7bae68aa6e657482d304362dc263e6f8fa36cea9c3` |
| `tools/video/fix05_aac_parity.cpp` | 19,301 B | `87ab1eb2381ae49630e07d64c9007c63bbb2cb465af27187458647999652adc9` |
| `tools/video/fix05_aac_edges.cpp` | 8,199 B | `4d0fa3b3e5f00eb5b1eddd5763ce2590900c0fdf2e28725cf14406732cdf94ef` |
| `tools/video/fix05_aac_fdk_semantics.cpp` | 7,736 B | `b851deef39aa1f154b97c7e9491ee52cd6e1c3bf52102f81a044609d6d179e6d` |
| `tools/video/fix05_flush_tail.cpp` | 2,356 B | `52d8e116908ee41ff292ff7cdbc2e0af83807f18b42aeaf888d80b42a4fdc30b` |
| `tools/video/fix05_indep_audio_tables.py` | 9,240 B | `77e669e0731387375b5a9bc7429ea4441dd917a1e0cacbc210c6d536dd09d044` |
| `tools/video/fix05_indep_loop.py` | 1,812 B | `0b28653d655e827386551976cc20b10a4ce43595c1dfb9d56a116985888b20c1` |
| `tools/video/fix05_verify_compare.py` | 7,064 B | `7bdaf9da121d694f3c4e8d272e5348ce5783b0be9b6b540b6160747412669bc2` |
| `reports/evidence/fix05/agent47_round2/evidence.json` | 24,598 B | `9cabc82c23f5ea03b165483884dd855ad6fca82054c46cd415d32f6e34d128ea` |
| `reports/evidence/fix05/agent47_round2/movie_audio_verify.jsonl` | 210,756 B | `b5a50699988bbcf2c0aa711992914d09ff9047c39b0da92f06632ec0f2d0ea61` |
| `reports/evidence/fix05/agent47_round2/aac_wrapper_edge_cases.json` | 3,622 B | `0ff9bfba741518137173cd81c2c40754a2c1ad5e9d468acd590e43be3ac6a693` |
| `reports/evidence/fix05/agent47_round2/aac_wrapper_edges.log` | 3,684 B | `d136c852022cdcc61d5684606843fa18d9f8a48fd383bdba0e98125ed07331fe` |
| `reports/evidence/fix05/agent47_round2/fdk_semantics.log` | 1,674 B | `deeced6f0c1aad2f8a11bfdb9b8d441bcfa29fe4fb753e44933daa4d2ecae4d9` |
| `reports/evidence/fix05/agent47_round2/compare_vs_ffmpeg.log` | 1,062 B | `437d964b140ddcc413daffe54af298f5bcba2b40da51eba6cc9179e677cc2e10` |
| `reports/evidence/fix05/agent47_round2/indep_audio_tables.log` | 76 B | `bab791ac209fa0b5b4fd2b5a4a2b710decdbb7353979ace12805a1adcaf0e9bd` |
| `reports/evidence/fix05/agent47_round2/owner_aac_on_original_tests.log` | 17,984 B | `3584cc02b27611987ea039dc8b19967bb9c679d78d19dd6d3ce69ab93462cf9e` |
| `reports/evidence/fix05/agent47_round2/owner_aac_off_default_tests.log` | 1,222 B | `de698265472dbb1d4933b63d1d418110da0b70b6a1d172430529539bb144d092` |
| `reports/evidence/fix05/agent47_round2/owner_movie_audio_tests.log` | 382 B | `50d7b579097b5a06c4852902d841c924044b695ab30f3b0d32c50ec0e6ba5e24` |
| `reports/evidence/fix05/agent47_round2/fdk_build_aac_host_info.txt` | 856 B | `d0eb57ed4666f23aaa1a42ad644bf352f62e3cdc1031d60ff8281a16ffa03ccf` |

Round 3 (part A production AAC build closure + part B trial integration evidence;
Part A commit `cf3b8af0` on top of merge `0908fa8a` = owner a44 `58eb89f8` + round-2
main line):

| File | Size | SHA-256 |
|---|---|---|
| `.github/workflows/build-ps4.yml` | 31,805 B | `58f4d3ed92c6403e5fb1e7acc77b74e609087a00f1b11e3670fca37f9b617af9` |
| `scripts/ps4/ci/build-ps4-runtime.sh` | 32,206 B | `2e586ad547b5702f4f8693665b714d48a97222b1461b8c989eec66951475d24c` |
| `scripts/ps4/ci/build-ps4-full-package.sh` | 41,222 B | `9caafdd27f08ce675a8f21c3bff59e79713057953246f2be73993078e4aa12e6` |
| `scripts/ps4/ci/validate-workflow.py` | 28,261 B | `7555142402d530a2fcd5734f60656b559b412c0fc7c2ecf3f37e1599658f7444` |
| `src/video/aac_decoder.h` | 4,199 B | `54a9938a041db898a7d313acace3f4b7f6d351a40000bcc193d4a9aa705f7ce2` |
| `src/video/aac_decoder.cpp` | 19,046 B | `e6d7d06b74db5a5b93ed7279d7cc91f7a57f8ca9a368e09371cc5374652f24f3` |
| `tests/video/aac_decode_tests.cpp` | 24,892 B | `899d7813d2edbf777d3ae0c51e2b6e21adc6612b98ad76312050c952a713480e` |
| `docs/ps4/video_backend_v2.md` | 23,689 B | `1430b6505a62e6cad623162f0274add659abb307f47b2fcc269e5bcb679fd3c4` |
| `reports/evidence/fix05/agent47_round3/partA_host_tests.log` | 4,656 B | `0ada5f2a0b980e4300fe45f225297e761357d3e49bb8f6c58aa8671156ea7511` |
| `reports/evidence/fix05/agent47_round3/partA_validate_workflow.log` | 142 B | `5798d41894f265a34330d13c0bfab8baf0f1aea1a95bf29e86e7c0c9e588c721` |
| `reports/evidence/fix05/agent47_round3/partA_validate_workflow_negative_tests.log` | 2,112 B | `f3d4b6ade4b1a5a96fa60d4011f6d4907d7ba73c182035643d76928fee53aac0` |
| `reports/evidence/fix05/agent47_round3/partA_synthetic_elf_closure.log` | 477 B | `e14bf818bd30d6acc86e3f1397b45810c6d9e25e503e332fb415df9604acc05c` |
| `reports/evidence/fix05/agent47_round3/integration_merge_tests.log` | 7,602 B | `6521a7a783c1cfa2f90eee5b53f331404cb497fc598193aee90a70e20cc2a7bb` |
| `reports/helpers/fix05-agent-47.md` | this report | - |

Rounds 1-2 did not modify production source files; round 3 modifies the 8 files
listed above. No original MP4s, PCM dumps, archives, binaries, or other game assets are
committed; the probes read originals/FDK/FFmpeg from the cache/work directory and write
only small derived JSON/logs (the 210 KB `movie_audio_verify.jsonl` is hashes/metadata
only). The trial-merge conflict resolution (a44+a43+a33) was done on a local scratch
branch only; it was not pushed (see Round 3 handoff).

## Verification

All commands run on `C:\dgps4-a47` Windows VM (agent-47), 2027-01-01 UTC.

1. Extract originals (85 files, rc=0):
   `python tools\video\extract_videos.py --out-dir C:\dgps4-a47\work\fix05\original_movies --manifest C:/dgps4-a47/work/fix05/extracted_manifest_full.json --ffprobe C:\ProgramData\chocolatey\lib\ffmpeg\tools\ffmpeg\bin\ffprobe.exe --ffmpeg C:\ProgramData\chocolatey\lib\ffmpeg\tools\ffmpeg\bin\ffmpeg.exe`
   → 85 MP4s, 484,012,981 B.
2. Original media probe (rc=0, ~6 min):
   `python tools\video\fix05_original_media_probe.py --extracted-manifest C:/dgps4-a47/work/fix05/extracted_manifest_full.json --movies-root C:/dgps4-a47/work/fix05/original_movies`
   → `wrote reports/evidence/fix05/original_media_probe.json (230342 bytes)`; summary
   `movie_count=85, probed=85, errors=0, sha256_verified=85, total_bytes=484012981,
   total_video_packets=8811, total_video_duration_s=354.18329`; `movies_with_b_frames`
   lists only `T_EVENT_010_090.mp4` (has_b_frames=1, packets_with_pts_ne_dts=9,
   ctts_boxes=1, ctts_nonzero_offsets=8); `matches_e04_committed_manifest` matched 85,
   mismatched 0. Logo decode lines (all three):
   `1920x1080 High@42 24/1 frames 973 decoded 973 vdur 40.541667 audio aac LC 48000 2ch`.
3. Demuxer harness compile (MinGW g++ 14.2.0, rc=0):
   `C:\mingw64\bin\g++.exe -std=c++17 -O2 -I C:\dgps4-a47\work\wt-par12\src\video demux_probe.cpp C:\dgps4-a47\work\wt-par12\src\video\mp4_demuxer.cpp -o demux_probe.exe`
   Run over all originals (rc=0): `summary files=85 ok=85 fail=0
   files_with_pts_ne_dts=1`; JSON `parsed_ok=85, failed=0, codecs=[avc1],
   dims=[1320x600, 1920x1080, 2560x1440], fps=[24.0, 30.0], audio_present=84,
   audio_missing=[T_FAM_RULE_CUTIN.mp4], audio_codecs=[aac-lc], audio_sample_rates=[48000],
   audio_channels=[2], audio_aac_lc_all=true, total_audio_samples=16642`.
   Movie 0 with `--samples 26` (rc=0):
   `pts_ne_dts_samples=9, pts_ne_dts_first_index=0, pts_ne_dts_keyframes=2,
   max_abs_composition_ticks=4000, edit_media_time=1000, duration_s=1.083333,
   sample_count=26, keyframe_count=2, audio_samples=52, audio_duration_s=1.109333`.
4. Cross-check candidate demuxer output vs `analysis/video/extracted_manifest.json` and
   `analysis/video/prepared_movies_manifest.json` via Python script: 84/85 exact property
   matches, single `T_FAM_RULE_CUTIN.mp4` total_ticks 42000 vs 41999; manifest policy
   `action` total bytes 376,766,973, `no_ctts_ok=66`, only index 0 output `has_ctts=true`.
   Bundle manifest checks: `analysis/bundle/bundle_lock.json` contains uniform720 fragment
   (118,386,369 B, `2d677fa4…`/`6badd1ba…`) and not the action-policy totals;
   `reports/tasks/p95.md` + `final_delivery.json` pin app0 manifest `370f53cf…`.
5. Source review verification: line-level inspection of `ps4_openh264_hook.cpp`,
   `mp4_demuxer.cpp/.h`, `ps4_decode_hook.h`, `video_player.cpp`, `video_service.cpp/.h`,
   `ps4_video_presentation.cpp`, `ps4_runtime_ports.cpp`, `ps4_audio_clock.cpp/.h`,
   `ps4_video_smoke_main.cpp`, `CMakeLists.txt`, `tests/video/ps4_backend_tests.cpp`,
   plus repository-wide greps for `submitGrain(`, `ps4AudioClock()`, `DG_VIDEO_ENABLE_OPENH264`,
   `aac`/`AacDecode`/`AudioDecoder` (no audio decoder in `src/` outside metadata/host CLI).
6. Not run by agent-47: OpenH264 build / hook binary execution on movie 0 or the uniform720
   pack (agent-8 is doing this); no console run; canonical PKG download not repeated
   (ELF OpenH264=OFF fact taken from p93/p95 reports and `final_delivery.json`).

Round 2 (owner snapshot `agent-44/fix05` @ `973c6bec`, bundle sha256 `51a41d47...`;
all run 2027-01-01 UTC; artifacts under `C:\dgps4-a47\work\fix05`):

7. Owner branch obtained via scp from agent-44 as a git bundle (117,904 B), fetched into
   local ref `a44/fix05` and checked out at `973c6bec`; `git log -1` confirmed
   2027-01-01T04:56:36Z. Source file SHA-256s recorded in
   `reports/evidence/fix05/agent47_round2/evidence.json`.
8. FDK-AAC v2.0.3 tarball hash verified `e25671cd...`; independent host FDK static lib
   built with MinGW g++ 14.2.0 (`libfdk-aac-dec.a`, 1,279,554 B, sha256 `2747fb34...`).
   Owner branch host build with `cmake -S tests/video -B host_build_a47 -G Ninja
   -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe
   -DDG_VIDEO_ENABLE_AAC=ON -DDG_AAC_INCLUDE_DIR=C:/dgps4-a47/work/fix05/fdk/fdk-aac-2.0.3
   -DDG_AAC_LIBRARY=<libdg_aac.a> -DDG_VIDEO_ENABLE_OPENH264=OFF -DDG_VIDEO_ENABLE_FFMPEG=OFF`
   then `cmake --build host_build_a47 --target dg_video_ps4_tests dg_movie_audio_tests`.
   Results: `dg_video_ps4_tests` PASS 1775 default; with `DG_VIDEO_ORIGINAL_DIR` set,
   PASS 3390 and `aac-original-movies: movies=85 with_audio=84 without_audio=1 non_lc=0
   failed=0 access_units=16642 pcm_frames=16916800 hash64=57d6d32059f9047e`; with
   `DG_VIDEO_ENABLE_AAC=OFF`, PASS 1772 and stub marker printed; same 3390 PASS when
   linking the archive from `build_aac.py` (`host_build_aacpy`).
   `dg_movie_audio_tests` without `DG_MOVIE_AUDIO_PCM_DIR`: PASS 2623 checks, 0 failures
   (real-PCM tests SKIP).
9. `build_aac.py --variant host` + `build-aac.sh` (bash `SOURCE_DATE_EPOCH=0`) host
   builds: 100 sources each; with `SOURCE_DATE_EPOCH=0` archives identical 1,241,074 B
   sha256 `0e28f4d5...`; without it two `build_aac.py` runs differ (`ec37dbe2...` vs
   `1a3fe550...`); `bash -n` on `build-aac.sh`, `fetch-aac-ci.sh`,
   `build-ps4-runtime.sh` all rc=0; `py_compile` on `build_aac.py` rc=0;
   `fetch-aac-ci.sh` local-tarball install/reuse/good-marker rc=0 and wrong
   `AAC_SHA256` rc=1 with no install dir created.
10. Independent FFmpeg 9.1 reference parity + wrapper verify over all 85 originals:
    `fix05_aac_parity.exe` (raw FDK; limiter off, trim 1024 + duration clip) and
    `fix05_owner_aac_verify.exe` (owner `libdg_video.a` + FDK) run on every
    `original_movies/**/*.mp4`; `fix05_verify_compare.py` -> `compare.log`: 0 mismatch;
    84 audio/1 no-audio; 16,642 AUs; owner 17,041,408 raw frames -> 16,916,800 presented
    frames, 0 padded; 81 silent bit-exact; 3 logos max abs 4 LSB/mean 0.3303/68.138 %
    exact/SNR 87.095 dB; owner raw logo PCM == independent raw FDK PCM sha256
    `0d1b21a6...`; movie0 presented sha256 `6c723ebf...`; all accessor invariants true.
    `fix05_indep_audio_tables.py` parsed ISO-BMFF audio tables for 84 movies, 16,642
    samples, 14,027,580 B, 0 mismatches vs owner `tableHash64`/`ptrDataHash64`/
    `readDataHash64`. `compare_vs_ffmpeg.log` retained in evidence folder.
11. Edge probes: `fix05_aac_edges.exe` (`aac_edges.log`, `edge_cases.json`),
    `fix05_aac_fdk_semantics.exe` (`fdk_sem.log`), `fix05_flush_tail.exe`, plus
    enumeration probe (`OK=0 NOT_ENOUGH=4098 SYNC=4097 PARSE=16386 DECODE=16388
    OUTBUF=8204`) — results and defects D1-D6/M1 above.
12. Not run by agent-47: no OpenOrbis target build (`build_aac.py --variant orbis`,
    PS4 ELF link/symbol audit), no physical console audio/GNM run; production AAC
    closure/wiring absent on owner snapshot (D6) so end-to-end playback not attempted.

### Round 3 verification (2027-01-01, on `wt-a47-r3` = `0908fa8a` + `cf3b8af0`)

1. Worktree/branch: `C:\dgps4-a47\work\wt-a47-r3` on local `agent-47/help-fix05`
   @ `0908fa8a` = merge of my round-2 line and owner `agent-44/fix05` `58eb89f8`
   (clean merge) + Part A commit `cf3b8af0` (8 files, +316/-5).
2. Part A static validation:
   - `python -X utf8 -m py_compile scripts\ps4\ci\validate-workflow.py scripts\ps4\ci\build_aac.py`
     -> rc=0.
   - `python -X utf8 scripts\ps4\ci\validate-workflow.py` ->
     `validate-workflow: checked .github\workflows\build-ps4.yml (57 steps, 4 pinned
     actions, toolchain v0.5.4, 0 error(s))` / `validate-workflow: OK` (rc=0).
   - `bash -n` on `build-ps4-runtime.sh`, `build-ps4-full-package.sh`,
     `fetch-aac-ci.sh` -> rc=0 each.
   - Negative mutation tests of `validate-workflow.py` on an isolated copy of
     `scripts` + `.github` (`C:\dgps4-a47\work\fix05\r3\neg_test.py`): wrong
     `AAC_SHA256`, dropped `fetch-aac-ci.sh` step in ps4-runtime, dropped
     `-DDG_VIDEO_ENABLE_AAC=ON`, replaced closure grep in full-package builder, wrong
     `AAC_VERSION` -> all rc=1 with the expected guard message; baseline copy rc=0.
     Log: `reports/evidence/fix05/agent47_round3/partA_validate_workflow_negative_tests.log`.
   - Synthetic ELF closure test (clang x86_64-linux + ld.lld; good.elf defines
     `aacDecoder_Open`/`aacDecoder_DecodeFrame` + marker; stub.elf carries
     `AAC: decoder is not compiled in this build`): good.elf passes marker/stub/symbol
     checks, stub.elf fails marker/stub/symbol checks. Log:
     `partA_synthetic_elf_closure.log`.
3. Part A host rebuild/retest in `C:\dgps4-a47\work\a47-host` (MinGW g++ 14.2, FDK-AAC
   v2.0.3 host archive): `dg_video_ps4_tests` PASS 3497 checks with originals /
   PASS 1786 without env (was 3496/1785; +1 for `aacDecoderBackend()` check);
   `dg_movie_audio_source_tests` PASS 64 checks (logo sha `ca3949c3...`, T_EVENT
   52,000 frames `6c723ebf...`, no-audio movie); `dg_movie_audio_tests` PASS 2623.
   Host binaries contain marker `ps4-fdk-aac-software-decode` and `aacDecoder_Open`,
   not the stub text.
4. Part B trial integration (`C:\dgps4-a47\work\wt-a47-merge`, local scratch
   `a47/scratch-merge`; NOT pushed): merged `origin/agent-43/help-fix05` `a676018f`,
   `origin/agent-44/fix05` `58eb89f8` (`b853c001`), `origin/agent-33/help-fix05`
   `d78ed761` (`ed08ddd3`). Configured root build `C:\dgps4-a47\work\a47-root-merge`
   with host FDK-AAC + host OpenH264 (built via `build_openh264.py --variant host`,
   586,634 B, `a3fe5980...`) and `-DDG_VIDEO_ENABLE_FFMPEG=OFF`; build OK.
   Test results (logs summarised in
   `reports/evidence/fix05/agent47_round3/integration_merge_tests.log`):
   - `dg_video_ps4_tests` PASS 4837; `dg_movie_audio_source_tests` checks=13316
     failures=0; `dg_movie_audio_playback_tests` checks=9721 failures=0;
     `dg_movie_audio_tests` PASS 2623; `dg_ps4_app_tests` all checks passed;
     `dg_ps4_runtime_engine_tests` PASS.
   - Independent FFmpeg golden reproduction: `pip install imageio-ffmpeg` (FFmpeg
     9.0.2) decoded `T_PRERENDER_OP_EN.mp4 -map 0:a:0 -f s16le -acodec pcm_s16le
     -ac 2 -ar 48000` -> 7,784,000 B / 1,946,000 frames / sha256
     `4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc` (matches
     a10's FFmpeg N-131233 golden). `dg_movie_audio_runtime_tests` with
     `DG_MOVIE_AUDIO_PCM_DIR` pointing at it: PASS 35 checks, 0 failures,
     `runtime pipeline: blocks=7602 frames=1946112 pcm_frames=1946000
     clock_s=40.544000 telemetry.callbacks=7607 pcm_mismatches=0`.
   - Boot logo (a33 F1 fix) with `DG_FIX05_LOGO_MP4` = original
     `T_PRERENDER_OP_EN.mp4`: `dg_ps4_boot_logo_present_tests` PASS checks=126
     (backend `ps4-openh264-software-decode`, 1920x1080 24fps 973 frames, 2482 ticks,
     service_frames=962 service_dropped=11 service_last_frame=972, end hold white),
     `dg_ps4_boot_logo_video_tests` PASS checks=168 (presented=973, uploads=973,
     frame0_rgba_sha256 `32731f4b47885d3b4f95968d17193edda666ec8567b95fa53b07fed603ceb2df`,
     last_rgba_sha256 `d7489c5f92e95426f405806b89a221d798c8dd31992b20de26caf7a97789fc99`).
   - Fixture conventions: a44 tests take `DG_VIDEO_MOVIE_DIR` = originals root; a43
     tests take it = prepared uniform720 pack (not present on a47 RDP; pointing it at
     raw originals yields 252 expected edit-list assertion failures, not a defect).
     a33 real-logo test takes `DG_FIX05_LOGO_MP4` or a `Logo/` dir under
     `DG_VIDEO_ORIGINAL_DIR`.
5. Not run / PENDING (truthful): `build_aac.py --variant orbis` (needs OpenOrbis
   sysroot + Orbis clang; not installed on this RDP), end-to-end GitHub Actions
   `ps4-runtime` / `ps4-full-package` jobs (first real Orbis link), prepared uniform720
   pack test sections (fixture absent), and all PS4 console audio/video/GNM playback.

## Handoff / Next steps

1. **Replace the canonical ELF with a real decoder build (fix05 acceptance blocker).**
   Build OpenH264 v2.6.0 Orbis `libdg_openh264.a` (agent-8/agent-29 work) or a static
   FFmpeg build with `DG_VIDEO_ENABLE_OPENH264=ON` (or FFmpeg found), prove
   `ps4OpenH264HookCompiled`/`createPs4OpenH264DecodeHook` are non-stub in the ELF, and
   rebuild the PKG. Current canonical `a1b86d9f…` returns "PS4 decode hook factory
   returned null" for every movie. Re-run release gate with the new ELF.
2. **Fix B-frame support in the OpenH264 hook instead of relying on `-bf 0` policy.**
   Decode samples in DTS order (as now), retain decoded frames and emit them in PTS order
   (reorder buffer bounded by `max |cts-ctts|`, 4 frames for movie 0; use container PTS
   for output ordering and seek-to-keyframe pre-roll). Add a unit test with a synthetic
   ctts or the original movie 0 copy; update `testPs4OpenH264RealMovies` to accept the
   action-policy copy (1320x600 movie_00) or add a dedicated movie-0 test. Until then,
   at minimum correct the error message and fail pack validation when action-policy
   `has_ctts=true` is shipped; note the uniform720 pack (85/85 `-bf 0`) passes today only
   because of policy. Commit the uniform720 manifest `370f53cf…` to the repo and make it
   the build default (p93 residual gap 4) so rebuilds do not regress to the action-policy
   copy pack.
3. **Close AAC production integration + A/V wiring on PS4 (updated after round 2).**
   The owner snapshot (`973c6bec`) now has a verified host FDK-AAC wrapper
   (`src/video/aac_decoder.*`) and `Mp4Demuxer` audio accessors (`audioSampleCount`,
   `audioSampleData`, `readAudioSample`, ASC, etc.) with parity evidence above, **but it
   is not in the production PS4 build or playback path yet (D6)**:
   - Add `fetch-aac-ci.sh` + `build_aac.py --variant orbis` to
     `scripts/ps4/ci/build-ps4-runtime.sh`, `build-ps4-full-package.sh` and
     `.github/workflows/build-ps4.yml` (mirror the OpenH264 steps; pin v2.0.3 tarball
     sha256 `e25671cd...`), pass `-DDG_VIDEO_ENABLE_AAC=ON -DDG_AAC_INCLUDE_DIR=...
     -DDG_AAC_LIBRARY=...`, and add an ELF closure guard (defined `aacDecoder_Open`,
     absence of "AAC: decoder is not compiled" stub marker / presence of a real backend
     marker) + `validate-workflow.py` / `ps4_cross_compile_audit.py` checks.
   - Fix D1-D5 in the wrapper/build script (symbolic FDK error strings; split-AU
     `needMoreInput` contract or document whole-AU-only; precheck buffer size so an AU
     is not lost; stop `flush()` on zero output and stop appending unbounded flush zeros
     in tests; set default `SOURCE_DATE_EPOCH` in `build_aac.py`). M1: document/populate
     `info()` before first decode.
   - Implement a production `MovieAudioPcmSource` over `Mp4Demuxer` + `AacDecoder`
     (head discard `outputDelay + max(editMediaTime,0)` = 1024 frames, clip to
     `round(durationSeconds*48000)`, originals produce exact target frames) and wire it
     to `MovieAudioGrainFeeder` (`movie_audio_output.*`) and
     `Ps4AudioRuntime::openWithCallback` / `MovieAudioRuntimeCallback` from
     `VideoService`; feed `Ps4AudioOutClock::submitGrain` from the real output thread.
     `runMovieSmoke`'s `submitGrain(chunk, chunk)` simulation is not audio evidence.
   - Re-run host parity (85 movies, logo reference `4a828b2f...`, movie0 `6c723ebf...`)
     and add a real-PCM run with `DG_MOVIE_AUDIO_PCM_DIR`; console GNM/audio playback
     remains PENDING until a physical PS4 run with the rebuilt package.
4. **Wire runtime movie triggers.** As agent-8 reported, `Ps4RuntimePorts`/`RuntimeEngine`
   never call `preload()/play()` in production (`boot_slice.cpp:1295-1363` boot logo
   player is metadata+timer only; `runtime_engine.cpp:512-531` only updates the service).
   Hook boot logo (movie_68/69/70 per language) and Event movies to
   `VideoService`/`Ps4VideoPresentation` so `stats.playCalls` becomes non-zero on device
   and the canonical video marker can fire. Verify two VideoService instances issue
   (P01-D) in the same change.
5. **Demuxer cleanups.** Make audio-table build failure non-fatal (match the comment),
   support in-band SPS/PPS `avc3` or reject explicitly, apply `editMediaTime` consistently
   (or document that prepared movies have no leading empty edits), and consider
   streaming/partial reads if RAM matters (or keep uniform720 where max file is 20.7 MB).
6. **Host test matrix before delivery.** Extend real-movie test to print per-movie
   PTS/PCM checks and decode at least movie_00 (B-frames/copy), movie_51 (no audio),
   logo EN/JP/SC (973 frames, 40.541667 s, AAC) from originals; cover both action-policy
   and uniform720 packs with `DG_VIDEO_ENABLE_OPENH264=ON`; include negative tests for
   stub factory and missing audio. Use `reports/evidence/fix05/original_media_probe.json`
   hashes as the ffmpeg reference for original files. Console GNM/present/hardware
   playback remains PENDING until a physical PS4 run (no console in the fleet).

### Round 3 handoff (fix05 owner a44 + a43 + a33 + integrator)

1. **Pick up Part A from `agent-47/help-fix05` (`cf3b8af0`).** It is on top of a merge
   of owner `58eb89f8` with my round-2 line; `git cherry-pick cf3b8af0` or merge the
   branch into `agent-44/fix05` (or have CI/a50 confirm) and run the real Linux
   `ps4-runtime` + `ps4-full-package` jobs once so `build_aac.py --variant orbis`
   + the ELF closure checks are exercised end-to-end for the first time.
2. **Resolve the a44/a43 `Mp4MovieAudioPcmSource` overlap before merge.** Recommendation
   from the verified trial merge: keep a43's path-based
   `src/video/mp4_movie_audio_source.{h,cpp}` + `tests/video/mp4_movie_audio_source_tests.cpp`
   (it already plugs into `MovieAudioPlayback`, `VideoService`, `ps4_runtime_ports`,
   and passes 13,316 checks on all 85 originals + 333 seek comparisons), keep a44's
   `aac_decoder.{h,cpp}` rewrite + `aac_decode_tests.cpp` (a43 compiles and passes
   unchanged against it), and drop a44's duplicate adapter + `movie_audio_source_tests.cpp`
   (or rename/adapt its 64 assertions if its `open(const Mp4Demuxer&)` API is wanted).
   For a33: combine in `ps4_runtime_ports.cpp` - a43's `openWithCallback` /
   `audioRenderCallback` / atomic movie-callback publish plus a33's `tickBootVideo()`;
   took a33 for `runtime_engine.*`, `ps4_entry.cpp`, `boot_logo_video_backend.*`,
   `tests/ps4_app/CMakeLists.txt`. Exercise `DG_VIDEO_MOVIE_DIR` prepared-pack test
   sections on a host that has the uniform720 pack, and set
   `DG_FIX05_LOGO_MP4`/`DG_MOVIE_AUDIO_PCM_DIR` as above to reproduce the round-3
   real-media results.
3. **Still PENDING for fix05 acceptance:** real Orbis link + PS4 console decode/audio
   verification (no toolchain/console on agent-47 RDP); no claims of console PASS are
   made here. a42 `75ef9698` is redundant with a44 `58eb89f8` for wrapper fixes (only
   its evidence logs are unique).

## Round 5 (2027-01-01, fresh RDP after round-4 provider free-limit): integrated candidate host + Orbis closure

### Round 5 summary

Round-4 scratch dirs (`wt-a47-r4*`, deps, OpenOrbis) were not restored after the RDP
replacement, so I rebuilt the whole toolchain and re-verified the **fully integrated
candidate** from origin on this fresh RDP: `agent-2/help-fix05` @ `50a60f91` (owner
`58eb89f8` + a50 `9bf32356` + a33 `b275d472` + a43 `fbdaa15a`) merged with
`agent-39/help-fix05` @ `6dc34488` (movie command routing) as merge commit
`23eab0b6c73f28cd9cfb57156515764f7dc6727b` (branch `a47/r5-dryrun`, tree
`28b90261...`). Only conflict: `tests/ps4_app/CMakeLists.txt` (kept both a33
`dg_ps4_boot_logo_present_tests` and a39 `dg_ps4_movie_command_routing_tests`).
Source tree is identical to agent-16's independent merge `923f2ab5`/`2883ee6d`
(`git diff 923f2ab5 23eab0b6` shows only a16's 7 report/evidence files).

Results on the merged candidate (all reproduced in this session, evidence in
`reports/evidence/fix05/agent47-r5/`):

- **Host clean build (MinGW g++ 14.2.0, Ninja, Release, 284/284 rc=0)** with
  `DG_VIDEO_ENABLE_OPENH264=ON` (host `libdg_openh264.a` 586,634 B sha256
  `a3fe5980...`), `DG_VIDEO_ENABLE_AAC=ON` (host `libdg_aac.a` 1,241,074 B sha256
  `0e28f4d5...`), `DG_VIDEO_ENABLE_FFMPEG=OFF`. Configure log confirms both real
  decoders enabled.
- **All 14 host suites rc=0** (details/excerpts in evidence):
  `dg_video_tests` 1117 checks; `dg_movie_audio_tests` 2755 (real goldens logo
  1,946,000 frames sha `4a828b2f...`, movie0 52,000 frames sha `6c723ebf...`,
  A/V sync ticks=2433 audio_driven=2433 max_drift=0.006000 s);
  `dg_movie_audio_source_tests` 13316 (originals 85 movies = 84 AAC + 1 no-audio,
  16,642 AUs, 16,916,800 frames, 333 seeks, logo PCM `ca3949c3...`);
  `dg_movie_audio_runtime_tests` 35 (7602 blocks, 1,946,112 hw frames, 1,946,000
  pcm frames, 0 mismatches); `dg_movie_audio_playback_tests` 9721 (logo originals
  `ca3949c3...`); `dg_runtime_tests` 6694 checks / 0 failures
  (`pack_digest=0ad3fad8...`); `dg_ps4_video_presentation_tests` 683;
  `dg_ps4_boot_logo_video_tests` 168 (real original logo backend
  `ps4-openh264-software-decode` 1920x1080 24fps 973 frames presented=973,
  frame0 RGBA sha `32731f4b...`, last `d7489c5f...`); `dg_ps4_boot_logo_present_tests`
  126 (fake + real logo presents=2433, mid 2304/2304 nonblack, final 0/2304);
  `dg_video_ps4_tests` 4837; `dg_ps4_movie_command_routing_tests` 799;
  `dg_ps4_runtime_engine_tests` PASS; `dg_story_tests` 19/19;
  `dg_ps4_app_tests` all checks passed.
- **Original-media coverage on the integrated stack:** `dg_video_ps4_tests` decoded
  all 85 originals with OpenH264 (`original-movies: movies=85 failed_movies=0
  bframe_movies=1 frames_decoded=1665 elapsed_ms=100293`), including the only
  B-frame/ctts original movie 0 `Event/T_EVENT_010_090.mp4` (1320x600, 24 fps,
  26 frames, `f0=0xdd4fc70aaa728fe8`, `full=0x47b702bb299c8aed`), and decoded all
  84 AAC tracks with FDK-AAC (`aac-original-movies: with_audio=84 without_audio=1
  failed=0 access_units=16642 pcm_frames=16916800`). `dg_ps4_movie_command_routing_tests`
  ran recovered EventScript scripts through `RuntimeEngine` + `MoviePresentationService`
  + real `VideoService` + OpenH264 on originals: `CS_Battle_FamRule_CutIn` 42
  ticks/presented/uploads, 41 last frame, auto-stop=1, ends=1;
  `CS_EVENT_END05_00` 270 ticks, wait_fullscreen_movie suspended and resumed
  (`wait_ticks=270`, `wait_resumes=1`, `finished=2`); `CS_Search_FamRoomDocuments`
  144 ticks, last_frame=143, routed_delta=6, unrouted_delta=20; 11 comic aliases
  match `comic_movies.json` sha `0f487b3c...`.
- **Real PS4 Orbis build of the integrated candidate (GNM=ON + OpenH264 + FDK-AAC)**
  `scripts/ps4/ci/build-ps4-runtime.sh` rc=0 on OpenOrbis v0.5.4 + clang 20.1.8,
  7 GNM `.sb` shaders validated, `pkg_validate` 28/28 OK, `SHA256SUMS.txt` re-checked:
  - `drunken_goddess.elf` 10,182,648 B sha256
    `3a982ce84889bb31015687f98eb0472a6c7fb1a5a484f2e6fd07bb6fdbee6101`
    (+40,152 B vs a2's pre-routing ELF `91a2b605...` 10,142,496 B);
  - `drunken_goddess.oelf` 10,433,192 B `dab302387e16d24d417e27856400e9c7f97b235a88bb4db26cefbeae0365eec4`;
    `drunken_goddess.eboot.bin` 8,364,176 B `51c09f777b2f5c0215bea072ea98d591778a35a217ae5fdd04e9817b13bfdc64`;
    `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` 10,944,512 B
    `4e7cf262c287a1d9d8fa666253edb807a19cf1eea4f01d52e2d159ab0a0fa9d0`;
  - `libdg_openh264_orbis.a` `b6b52ad1...`, `libdg_aac_orbis.a` `20f965bc...`,
    `libopengnm.a` `fd82adff...` identical to a2; shader manifest sha `8cfd506e...`;
    locally built `opengnm-psbc.exe` 91,374,197 B sha `4a0fe8c2...` differs from
    a2's `a73f7559...` (host build non-reproducibility, same size class; not a
    source regression - the shaders/manifest are validated).
- **Independent ELF static closure on the new ELF** (`llvm-nm`/`llvm-objdump`):
  18 direct call xrefs into the static decode libraries (WelsCreateDecoder 1,
  WelsDestroyDecoder 3, aacDecoder_Open 1, SetParam 1, ConfigRaw 1, Fill 2,
  DecodeFrame 2, Close 7; addresses in `elf_closure.txt`); no undefined Wels or
  aacDecoder symbols; `ps4OpenH264HookCompiled()` returns 1 (`b0 01`),
  `aacDecoderCompiled()` returns 1, `ps4FfmpegHookCompiled()` returns 0 (`31 c0`,
  intended OFF stub); `dt_needed` includes `libSceGnmDriver.so`,
  `libSceVideoOut.so`, `libSceAudioOut.so`; routing symbols are linked
  (`MoviePresentationService` ctor/dtor/vtable, `resolveMovieKey`,
  `on_presentation_event`, `tick`, `startMovie`, `setResumeExternalCallback`,
  `accepts_presentation_event`, `RuntimeEngine::Impl::resume_story_after_movie_wait`)
  and `RuntimeEngine` calls `MoviePresentationService::tick` (0xbb2e6) and
  `setResumeExternalCallback` (0xbe1af); strings contain the OpenH264 backend
  marker, the comic alias path, `wait_fullscreen_movie`, and the ctts/B-frame
  duplicate-pts diagnostic.

### Round 5 review findings

- **R5-F1 (resolved in candidate) B-frame/ctts original movie 0 works.** The a2 hook
  already contains the presentation-order permutation (`displayOrder_`/`sampleDisplay_`
  sorted by `pts`, duplicate-pts rejection, keyframe reset in decode order); no
  cherry-pick of a8 `2fd9fab4` is needed on this base. Verified by direct decode of
  `Event/T_EVENT_010_090.mp4` (frame 0 + full 26 frames hashes) in `dg_video_ps4_tests`.
- **R5-F2 (resolved in candidate) movie routing is live in the PS4 entry config.**
  `ps4_entry.cpp` sets `enable_story=true`, passes the shared `ports.videoService()`
  and `shared_video_preload` (routing to real app0 `movie_NN.mp4` keys), and
  `RuntimeEngine::initialize` installs `MoviePresentationService` as router
  presentation+dialogue service only when `enable_story && event_router && story_vm`;
  `tick()` observes the shared service's `Ended` state and releases the texture when
  `KeepOnEnd=false` (`auto_stops=1` observed).
- **R5-F3 (limitation, not a defect) prepared uniform720 pack tests were skipped.**
  `DG_VIDEO_MOVIE_DIR` (uniform720 pack) was not restored on this fresh RDP, so
  `mp4_movie_audio_source_prepared`, `playback_prepared`, `ps4_openh264_real_movies`
  and the prepared `real-movies 85` subtest report `skipped`; this is why
  `dg_video_ps4_tests` shows 4837 checks here vs 24002 on a2 (which ran both packs).
  Every section gated on restored inputs (all 85 originals, 3 logos, PCM goldens,
  `DG_FIX05_LOGO_MP4`) ran and passed.
- **R5-F4 (residual, same as a2) real-logo wall-clock boot test drops 11 frames.**
  `dg_ps4_boot_logo_present_tests` real-logo run shows `service_frames=962`,
  `service_dropped=11`, `service_last_frame=972`, `presents=2433` (wall-clock
  driven), while the deterministic `dg_ps4_boot_logo_video_tests` presents all 973
  frames. Not a regression from a39; still worth an owner note since 962/973 is not
  a full-rate boot logo on slow hosts.
- **R5-F5 (console-PENDING, unchanged):** GNM present/flip, `sceVideoOut`/`sceAudioOut`
  on device, real-time H.264/AAC hardware-independent decode timing, and PKG
  installation/boot on a physical PS4 were **not** executed (no PS4 hardware in
  this session). `pkg_validate` 28/28 is fake-PKG structural validation only.

### Round 5 changes

- No product source changes from agent-47 this round (the integrated candidate is
  verified as-is; a16 already published the same merge `2883ee6d` / `923f2ab5`).
- Added evidence: `reports/evidence/fix05/agent47-r5/commands.md`,
  `host_tests_summary.txt`, `host_details_excerpt.txt`, `elf_closure.txt`.
- Appended this Round 5 section to `reports/helpers/fix05-agent-47.md`.

### Round 5 handoff / next steps

1. **Owner a44: integrate a2 `50a60f91` + a39 `6dc34488`** (or a16's
   `2883ee6d`/`923f2ab5`) and re-deliver. Both independent host runs (a16 and this
   one) are green, and the Orbis ELF/package closure for the merged tree is now
   proven (`3a982ce8...`, 28/28 pkg_validate).
2. Run the `DG_VIDEO_MOVIE_DIR` prepared-pack tests on a host that still has the
   uniform720 pack (a2's 24,002-check run) before final acceptance.
3. Physical PS4 console verification (install PKG, boot logo, EventScript
   fullscreen movie with wait resume, audio-out) remains required for console
   PASS; everything console-side is unverified here.
