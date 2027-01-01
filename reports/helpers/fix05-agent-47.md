# fix05 — Original media decode probe + PS4 OpenH264 hook / MP4 demuxer / A/V wiring review (agent-47 helper)

## Summary

Helper subtasks taken on fix05 (owner agent-44): (1) independent ORIGINAL-MEDIA DECODE
PROBE for all 85 shipping movies + the 3 localized boot logos, and (4) review of the
candidate video stack (`ps4_openh264_hook.cpp`, `mp4_demuxer.cpp`, selection, audio sync)
against the original media properties.

Delivered evidence (all committed on `agent-47/help-fix05`, no game binaries):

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

## Changes

New files on branch `agent-47/help-fix05` (from `origin/main` `b4908bf5`):

| File | Size | SHA-256 |
|---|---|---|
| `tools/video/fix05_original_media_probe.py` | 20,943 B | `4b64a4ebc02498948a09a64f013354a081cacdb2b338c937ab4f80f8df2c5d9b` |
| `tools/video/fix05_demux_probe.cpp` | 4,334 B | `39d3512f109e8b89dbaec22470e2ad760f4be648321778bd8cb6f309ad36042f` |
| `reports/evidence/fix05/original_media_probe.json` | 230,342 B | `e28eed239b12a7b290dd4439c69577d3b7a95519b72030ed3e5df95a48cc28fe` |
| `reports/evidence/fix05/demux_probe_originals.json` | 60,318 B | `1726154bcd8b3bf1ef86e7a578a7a7711ad25e788fb1351d6142b087b87d2247` |
| `reports/evidence/fix05/demux_probe_movie0_samples.json` | 4,013 B | `6c84f20e0843237869a112216a8d60628db7035ac8dd5fd46e59e4fdf6813064` |
| `reports/helpers/fix05-agent-47.md` | this report | — |

No production source files were modified. No original MP4s, PNGs, or other game assets
are committed; the probe reads originals from the cache/work directory and writes only
small derived JSON.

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
3. **Implement AAC-LC decode + A/V wiring on PS4.** Add an audio-sample API to
   `Mp4Demuxer` (expose AAC access units from the parsed audio stbl) and decode AAC-LC
   48 kHz stereo to PCM (static FFmpeg libavcodec/swresample is the documented plan in
   `docs/ps4/video_playback.md`; if OpenH264-only build, a separate AAC decoder must be
   linked). Feed PCM through the Mixer/sceAudioOut path for movie audio and call
   `Ps4AudioOutClock::submitGrain(frames, contentFrames)` from the real output thread, or
   set `AudioSyncMode`/`setAudioAvailable(false)` until audio decode exists so playback
   uses wall time cleanly. `runMovieSmoke`'s `submitGrain(chunk, chunk)` simulation is
   not audio evidence; add a test decoding real AAC from original movie 0 / logo and
   hashing PCM vs ffmpeg reference (`4a828b2f…` for logo audio).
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
