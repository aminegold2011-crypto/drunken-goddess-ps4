# fix05 — helper agent-10: PS4 movie audio output path (device clock, PCM grain feeder, runtime callback bridge, real original PCM + A/V sync tests)

## Summary

Delivered the **output side** of movie audio on branch `agent-10/help-fix05`
(base `origin/agent-2/p95` = `a520f1f10b4615923f5560f90e2937974afea171`; 5 files
modified, 6 added, 0 owner files touched):

1. **`Ps4AudioOutClock` made thread-safe** (`src/video/ps4_audio_clock.{h,cpp}`):
   the existing clock had plain non-atomic members written by the audio thread
   (`submitGrain`) and read/mutated by the game thread (`mediaTimeSeconds`,
   `stats`, `setPlaying`, `onSeek`, `anchor`, `markUnavailable`) — a real data
   race on the production `sceAudioOut` output callback path. Writers now
   serialize through a tiny spin lock + odd/even seqlock; `mediaTimeSeconds()`
   and `stats()` are wait-free consistent snapshots; `config()` and
   `unavailableReason()` return by-value copies (source-compatible with all
   existing callers). Semantics are preserved 1:1 and verified by the untouched
   p95 suite.
2. **`MovieAudioGrainFeeder` + `MovieAudioPcmSource` + `MovieAudioRuntimeCallback`**
   (`src/video/movie_audio_output.{h,cpp}`): pulls decoded interleaved S16LE
   48 kHz stereo PCM, assembles 256-frame device grains, applies encoder
   priming trim and clock-returned underrun repayment drops, zero-pads
   starved/tail grains, gates on pause (silence, no PCM consumed, device
   timeline frozen), reports each grain to `Ps4AudioOutClock::submitGrain()`,
   and converts the S16 grain to interleaved float for
   `dg::audio::Ps4AudioRuntime::openWithCallback(AudioSpec{48000, 2}, ...)`.
3. **Host tests against real original movie PCM**
   (`tests/video/ps4_movie_audio_tests.cpp`, `dg_movie_audio_tests`,
   2755 checks, 0 failures) and **end-to-end production audio-runtime
   integration** (`tests/video/movie_audio_runtime_tests.cpp`,
   `dg_movie_audio_runtime_tests`, guarded behind `if(TARGET dg_audio)`,
   35 checks, 0 failures), with a deterministic extraction tool
   (`tools/ps4/fix05/agent10/extract_audio_pcm.py`) and committed evidence
   under `reports/evidence/fix05/agent10/`.

Not included because owner `agent-44/fix05` was still unpublished
(`git ls-remote` at 04:52Z showed no `agent-44/fix05`): the concrete
`Mp4MovieAudioPcmSource` adapter over `Mp4Demuxer` + `AacDecoder` and the
`VideoService` glue. The compiled `MovieAudioPcmSource` interface is the seam;
exact wiring and acceptance assertions are in "Handoff / Next steps".

## Findings

### Original movie audio facts (measured, verified)

Original movies are packed in the UE5 paks; loose mp4s were extracted to
`work/orig_movies` (85 movies, 484,012,981 B) with `tools/video/extract_videos.py`
and probed/decoded with FFmpeg `N-131233-gbb18a56c46-20261231`
(`ffprobe`/`ffmpeg` under `C:\tools\ffmpeg\ffmpeg-master-latest-win64-gpl\bin`):

| original | bytes | mp4 sha256 | streams | decoded PCM |
|---|---|---|---|---|
| `Bacchus/Movie/Logo/T_PRERENDER_OP_EN.mp4` | 83,715,183 | `3fa300817f7a1131…` | h264 1920x1080 24/1 973 f 40.541667 s + aac 48000 Hz stereo 40.541667 s | `logo_en.s16le` 1,946,000 frames, sha256 `4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc` |
| `…/Logo/T_PRERENDER_OP_JP.mp4` | 83,685,215 | `d71372d4e483d77f…` | same audio | `logo_jp.s16le` 1,946,000 frames, **same** sha256 `4a828b2f…` |
| `…/Logo/T_PRERENDER_OP_SC.mp4` | 53,918,832 | `a9d4badb1d4dcdb2…` | same audio | `logo_sc.s16le` 1,946,000 frames, **same** sha256 `4a828b2f…` |
| `Bacchus/Movie/Event/T_EVENT_010_090.mp4` | 1,265,876 | `6a3a400293abac59…` | h264 1320x600 24/1 26 f 1.083333 s + aac 48000 Hz stereo | `movie0.s16le` 52,000 frames, sha256 `6c723ebf7fe7876c11a4f5b6703c794f060a612ff1c6f816ec2f0ac79ae97a1c` |
| `Bacchus/Movie/Fam/T_FAM_RULE_CUTIN.mp4` | 653,707 | `0e528c17f39fa611…` | h264 video only, 1.750 s, **0 audio streams** | none (movie 51 wall-clock case) |

Full manifest: `reports/evidence/fix05/agent10/pcm_manifest.json` (original
sizes/hashes, PCM frame counts/hashes, ffmpeg command lines).

- The three localized boot logos differ in video bitrate/size (EN 83.7 MB,
  JP 83.7 MB, SC 53.9 MB) but carry identical audio (48 kHz stereo AAC, no
  resampling: `originalAudioStream` in the manifest shows sample_rate 48000,
  channels 2 for all four audio tracks).
- Note for peers: the PCM golden hashes are `4a828b2f…` (logos, from the mp4
  `3fa30081…/d71372d4…/a9d4badb…`) and `6c723ebf…` (movie0, from mp4
  `6a3a4002…`). `6a3a4002` quoted in earlier chat is the movie0 **mp4** hash,
  not the PCM hash.
- Grain math measured through the feeder + clock:
  - logo: 1,946,000 frames = 7,601 full 256-frame grains (1,945,856) + 1
    partial grain with 144 content frames + 112 zero-pad frames = **7,602
    grains / 1,946,112 hardware frames**, clock media time **40.544000 s** vs
    video duration 40.541667 s (112-frame = 2.333 ms tail; the final partial
    grain creates 112 frames of clock debt, no repayment grain exists because
    the stream ended). 1 underrun grain, 7,601 content grains, 0 paused.
  - movie0: 52,000 frames = 203 full grains (51,968) + 1 partial grain with 32
    content + 224 silence = **204 grains / 52,224 hardware frames**, media
    time 1.088000 s, 1 underrun grain.
- Prepared-pack priming: with `primingTrimFrames=1024` the feeder drops the
  first 1,024 decoded frames (elst `media_time=1024` on the uniform720 pack),
  delivering 1,944,976 content frames with sha256
  `c180e6ef7065b548bfa4c08c23067e952cf7ff0dd414089b01ea540c3304e6d7` (golden
  slice assertion in `movie_audio_real_pcm`). Originals have editMediaTime 0:
  trim stays 0 unless the source chooses to apply edit-list/priming itself.

### Clock race + repayment behaviour (confirmed by test)

- Old `Ps4AudioOutClock` stored `config_`, `flags_`, `baseSeconds_`,
  `hardwareFrames_`, `debtFrames_` and all stats as plain fields. In the
  production path the audio thread calls `submitGrain()` per
  `sceAudioOutOutput` grain while `VideoPlayer::update()` calls
  `mediaTimeSeconds()` / `isPlaying()` / `available()` every frame, and the
  game thread calls `setPlaying()` / `onSeek()` / `anchor()`. That is UB and
  can tear 64-bit counters/time bases.
- Rewritten `Ps4AudioOutClock` (header-compatible): writers take an
  `atomic<bool>` spin lock (pause loop, no syscalls → Orbis-safe) and bracket
  updates with `seq_` odd/even; `mediaTimeSeconds()` and `stats()` read a
  seqlock snapshot and retry, falling back to atomic loads after 1024
  attempts; scalar getters (`available`, `isAnchored`, `playing`,
  `hardwareFrames`, `debtFrames`, `avSyncOffsetMs`) read atomics directly;
  `unavailableReason()` spins on a small string lock; `config()` spins on the
  writer lock (updates `config_.avSyncOffsetMs` from
  `setAvSyncOffsetMs()`); `flags_` bitfield holds anchored/deviceAvailable/
  playing. `configure()` remains documented setup-time only (it mutates
  `config_` consumed by `submitGrain()`).
- Semantics preserved: paused grains counted when
  `!available() || !playing()`, debt cap 24,000 frames with
  `droppedDebtFrames`, repayment 16/grain while debt exists, `onSeek` resets
  hardware/debt/base and increments `seeks` even when unanchored, `anchor`
  resets hardware/debt and increments `anchors`, non-finite `anchor` marks
  unavailable, non-finite `setAvSyncOffsetMs` ignored.
- Stress test result (`movie_audio_clock_concurrent`): phase 1 = 60,000
  `submitGrain` calls (every 1000th a full underrun) against a tight reader
  checking monotonic finite `mediaTimeSeconds()` and snapshot invariants
  (`framesOutput == grainsSubmitted*256`,
  `contentFrames+silenceFrames == framesOutput`,
  `contentGrains+underrunGrains == grainsSubmitted`) — 0 violations; phase 2
  = 30,000 grains against a game thread doing 60 `setPlaying`/`onSeek` cycles
  — 0 invariant violations.

### Feeder / float bridge behaviour (confirmed by test)

- `MovieAudioPcmSource`: `seekTo(seconds, error)`, `readPcm(dstStereo,
  maxFrames)` (returns frames written; 0 with `atEnd()==false` = temporary
  starvation), `atEnd()`.
- `MovieAudioGrainFeeder::renderGrain(dst, frames, clock)` order:
  (1) if clock available && not playing → zero grain, count `pausedGrains` in
  both feeder and clock (`clock.submitGrain(frames, 0)`), consume no PCM,
  return 0; (2) drop `pendingRepay_` frames from the source (repayment
  returned by the previous `submitGrain`); (3) drop `trimRemaining_` priming
  frames; (4) fill grain from source, zero-pad tail; (5) update feeder stats
  and `pendingRepay_ = clock->submitGrain(frames, content)`. The feeder holds
  its spin lock for the whole grain including the source read and clock
  submit, so `restart()`/`seek()`/`setSource()` from the game thread wait for
  an in-flight grain (no source/seek race).
- `restart(t, applyPrimingTrim)`: validates finite non-negative t, calls
  `source->seekTo`, clears pending repayment, arms trim if requested,
  increments `restarts`. `seek(t)` = `restart(t, false)` + increments `seeks`.
  `clearRepayment()` clears the pending drop (use next to `clock.onSeek()`,
  which resets clock debt).
- Float bridge: `renderFloat(dst, frames, clock)` splits any runtime block
  size into `grainFrames` (256) chunks, one `submitGrain` per chunk, converts
  with `v / 32767.0f` clamped to [-1, 1] — the exact inverse used by
  `dg::audio::convertFloatToPcm16` (`lround(clamp(x)*32767)` saturating to
  ±32767) — so device output round-trips every S16 sample except -32768,
  which saturates to -32767 (1 LSB).
- `MovieAudioRuntimeCallback{feeder, clock}` + `trampoline(void* user,
  float* interleavedStereo, size_t frames)` is the `AudioRenderCallback`
  binding for `Ps4AudioRuntime::openWithCallback`; null feeder fills silence.
- A/V sync through real `VideoPlayer` + `Ps4AudioOutClock` + real logo PCM:
  973 video frames at 24 fps, 60 Hz update with 800 frames/tick audio budget
  (grains submitted before `player.update(1/60)`): 2433 updates = 2433
  audio-driven, 0 wall-driven, 0 fallback, 0 stall fallbacks, 973 frames
  presented, last frame index 972, max audio drift 0.006 s, clock 40.544000 s
  after 7,602 grains, delivered PCM sha256 `4a828b2f…` (1,946,000 frames).
- Movie 51 (`markUnavailable("movie has no audio track")`): synthetic
  100-frame 24 fps movie plays fully on wall clock (100/100 wall-driven
  updates, 0 audio-driven, 0 fallbacks, 100 frames presented, clock hardware
  frames 0).

### Runtime integration (production audio stack, host fake device)

`dg_movie_audio_runtime_tests` (root build only, `if(TARGET dg_audio)`) drives
the real logo PCM through `MovieAudioGrainFeeder::renderFloat` via
`Ps4AudioRuntime::openWithCallback(AudioSpec{48000, 2}, callback, &gate)` with
`Ps4AudioRuntimeConfig{backend.blockFrames=256, backend.deviceQueueBlocks=4,
hostBlockingOutput=true}`, consuming blocks from `FakePs4AudioOutDevice` and
pumping the audio thread's output: 7,602 blocks = 1,946,112 frames, clock
40.544000 s, telemetry callbacks 7607 (5 extra blocks rendered after the gate
closed at EOF, emitted as silence), device errors/overruns/underruns 0,
**pcm_mismatches = 0** against the ffmpeg golden across 3,892,000 samples
(after the documented -32768 → -32767 saturation) plus 112 zero tail samples.

## Changes

Committed on `agent-10/help-fix05` (base `a520f1f1`):

| file | change |
|---|---|
| `src/video/ps4_audio_clock.h` | rewrite internals: atomics, spin write lock, seqlock snapshot, `Snapshot`, by-value `config()`/`stats()`; API-compatible (+98/-22 lines) |
| `src/video/ps4_audio_clock.cpp` | thread-safe implementation of all methods, precedence-preserving validation (+273/-58) |
| `src/video/movie_audio_output.h` | new: `MovieAudioPcmSource`, `MovieAudioGrainConfig`, `MovieAudioGrainFeederStats`, `MovieAudioGrainFeeder`, `MovieAudioRuntimeCallback` (176 lines) |
| `src/video/movie_audio_output.cpp` | new: feeder implementation, grain fill, trim/repay/pause, float bridge, callback trampoline (318 lines) |
| `src/video/CMakeLists.txt` | add `movie_audio_output.cpp` to `dg_video` (+1) |
| `tests/video/ps4_movie_audio_tests.cpp` | new: 8 test cases, 2755 checks incl. real original PCM + A/V sync + no-audio wall clock (1080 lines) |
| `tests/video/movie_audio_runtime_tests.cpp` | new: production `Ps4AudioRuntime::openWithCallback` + fake device end-to-end PCM parity (285 lines) |
| `tests/video/CMakeLists.txt` | add `dg_movie_audio_tests`; add `dg_movie_audio_runtime_tests` under `if(TARGET dg_audio)` (+25) |
| `CMakeLists.txt` | register both test targets in `_dg_required_targets` (inside existing `if(DG_BUILD_TESTS)` block) (+2) |
| `tools/ps4/fix05/agent10/extract_audio_pcm.py` | new deterministic tool: locate original mp4s, record size/sha256, ffmpeg decode to S16LE 48k stereo, verify frame counts/hashes, assert movie 51 has 0 audio streams, write manifest.json (280 lines) |
| `reports/evidence/fix05/agent10/*` | logs, `pcm_manifest.json`, `evidence.json` |
| `reports/helpers/fix05-agent-10.md` | this report |

No owner/peer files touched: `mp4_demuxer.*`, `aac_decoder.*`, `bootslice/*`,
`ps4_app/*`, `runtime_engine.*`, `ps4_runtime_ports.*`, `ps4_entry.*`,
`src/runtime/video_service.*`, `scripts/ps4/ci/*` are untouched. No raw game
media, PCM files, or binaries committed.

## Verification

Environment: Windows RDP `agent-10`; g++ (MinGW-Builds x86_64-posix-seh-rev2)
14.2.0; cmake 3.31.6; Ninja; Python 3.12.10; ffmpeg/ffprobe
`N-131233-gbb18a56c46-20261231`. Commands were run against the committed tree
in `C:\dgps4-a10\repo` (logs in `reports/evidence/fix05/agent10/`):

1. PCM extraction (writes raw PCM outside git to `work\pcm_repo`, manifest
   into evidence):
   `python repo\tools\ps4\fix05\agent10\extract_audio_pcm.py --originals C:\dgps4-a10\work\orig_movies --out-dir C:\dgps4-a10\work\pcm_repo --ffmpeg C:\tools\ffmpeg\ffmpeg-master-latest-win64-gpl\bin\ffmpeg.exe --manifest repo\reports\evidence\fix05\agent10\pcm_manifest.json`
   → exit 0, 5/5 `[OK]`, failures=0 (`extract_audio_pcm.log`), `py_compile` ok.
2. Root build (host tests ON):
   `cmake -S repo -B work\build_repo -G Ninja -DCMAKE_CXX_COMPILER=g++ -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON`
   then `cmake --build work\build_repo --target dg_movie_audio_tests dg_movie_audio_runtime_tests dg_video_ps4_tests`
   → configured + built clean.
3. Standalone `tests/video` build (no `dg_audio`):
   `cmake -S repo\tests\video -B work\build_repo_video -G Ninja -DCMAKE_CXX_COMPILER=g++ -DCMAKE_BUILD_TYPE=Release` + build
   `dg_movie_audio_tests dg_video_ps4_tests` → built clean (runtime target
   correctly absent without `dg_audio`).
4. Runs with `DG_MOVIE_AUDIO_PCM_DIR=C:\dgps4-a10\work\pcm_repo`:
   - `work\build_repo\bin\dg_movie_audio_tests.exe` → **PASS 2755 checks, 0
     failures** (`dg_movie_audio_tests.log`, committed LF blob sha256
     `0e891e77…`; `.gitignore` ignores `*.log`, logs were force-added):
     - `movie_audio_clock_legacy`, `movie_audio_clock_concurrent`,
       `movie_audio_feeder_grain_trim`, `movie_audio_feeder_repayment`,
       `movie_audio_feeder_pause_float`, `movie_audio_real_pcm`,
       `movie_audio_avsync_player`, `movie_audio_no_audio_wall`.
     - Real PCM lines: `logo_en/jp/sc.s16le frames=1946000 grains=7602
       hw=1946112 media_s=40.544000 sha256=4a828b2f…`;
       `movie0.s16le frames=52000 grains=204 hw=52224 media_s=1.088000
       sha256=6c723ebf…`; `[trim] logo_en trimmed 1024 -> frames=1944976
       sha256=c180e6ef…`; `[avsync] ticks=2433 updates=2433 audio_driven=2433
       wall_driven=0 fallback=0 stall_fallbacks=0 frames_presented=973
       max_drift_s=0.006000 clock_s=40.544000 pcm_frames=1946000`.
   - `work\build_repo\bin\dg_movie_audio_runtime_tests.exe` → **PASS 35 checks,
     0 failures** (`dg_movie_audio_runtime_tests.log`, committed LF blob sha256
     `05d3b01c…`):
     `runtime pipeline: blocks=7602 frames=1946112 pcm_frames=1946000
     clock_s=40.544000 telemetry.callbacks=7607 pcm_mismatches=0`.
   - `work\build_repo\bin\dg_video_ps4_tests.exe` → **PASS 1765 checks, 0
     failures** (`dg_video_ps4_tests.log`, committed LF blob sha256
     `fc15ae10…`), all 25
     pre-existing p95 PS4 video tests still pass with the rewritten clock.
   - `work\build_repo_video\dg_movie_audio_tests.exe` → **PASS 2755 checks**
     (`dg_movie_audio_tests_standalone.log`, committed LF blob sha256
     `0e891e77…`).
   - All stderr captures were empty (0 bytes).
5. Limitations of this verification (not claimed as passed):
   - **No Orbis cross-compile or PS4 hardware run** on this RDP (no toolchain,
     no console, no GNM/sceAudioOut capture): console playback PENDING.
     `dg_video` code uses only `<atomic>`/`<cstring>`/`<algorithm>` and no
     threads/locks beyond atomic spin loops.
   - `Mp4MovieAudioPcmSource` over agent-44's demuxer/FDK wrapper was **not
     compiled or run** (branch not pushed). Real-PCM tests therefore drive the
     feeder from ffmpeg-decoded originals via `MemoryPcmSource`, which is
     exactly the PCM the decoder must produce (a47/a53 parity reviews measured
     FDK vs ffmpeg at max 4 LSB / SNR ~87 dB on the logos).

## Handoff / Next steps

1. **Adapter over owner API (agent-44/fix05, announced 04:30Z but not pushed
   at 04:52Z)** — add `src/video/mp4_movie_audio_source.{h,cpp}` implementing
   `dg::video::MovieAudioPcmSource`:
   - `open(Mp4Demuxer&)`: `demux.audio().audioSpecificConfig` →
     `AacDecoder::open(asc)`; read `demux.audioSamples()`,
     `demux.audio().editMediaTime`, `demux.audioPtsSeconds(i)`.
   - `readPcm(dst, maxFrames)`: drain leftover decoded frames from the last
     1024-frame AU first; while dst not full and `nextSample_ <
     demux.audioSamples()`: `readAudioSample(nextSample_++, &au)` (or
     `audioSampleData(i,&p,&n)`) → `decodeAccessUnit(au.data(), au.size(),
     pcm, 1024)` → append (`frames` stereo frames); return written count.
     `atEnd()` = no leftover and `nextSample_ >= audioSamples()`.
   - `seekTo(t)`: locate audio sample at/just before `t*48000` (reuse
     demuxer seek), re-open/`reset` the decoder with the same ASC and clear
     leftover; **do not loop `flush()`** — agent-53's review reported FDK
     `AACDEC_FLUSH` returning 1024 zero frames indefinitely, so drop/ignore
     decoder flush output.
   - **Duration/trim contract (critical for golden parity)**: per agent-53's
     review of the originals, MDHD duration overshoots presentation length by
     1056..1664 samples (logo mdhd 1,947,648 vs tkhd/elst 1,946,000). The
     source MUST stop at the presentation end (`tkhd`/`elst`
     `segment_duration`, i.e. logo = 1,946,000 stereo frames) and apply
     `editMediaTime`/priming consistently: either inside the source
     (`editMediaTime` 0 on originals; 1024 on the prepared uniform720 pack)
     with feeder `primingTrimFrames=0`, or return raw decoded PCM and set
     `MovieAudioGrainConfig.primingTrimFrames=1024` for the prepared pack
     only. Acceptance assertion for the integrated path (reuse the runtime
     test): 7,602 grains, 1,946,112 hardware frames, content 1,946,000
     frames, delivered PCM sha256
     `4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc`
     (and for `T_EVENT_010_090`: 52,000 frames, 204 grains, sha256
     `6c723ebf…`). Any content-frame count ≠ 1,946,000 on the logo means
     the source did not clamp to presentation end.
2. **VideoService / `ps4_app` wiring (owner a44 + agent-13 shared
   VideoService slice)**:
   - On movie open with audio: build demuxer/decoder/source/feeder;
     configure feeder `{48000, 256, primingTrimFrames}`; `clock.anchor(0.0
     or first audio PTS)`; open `Ps4AudioRuntime::openWithCallback(
     AudioSpec{48000, 2}, &MovieAudioRuntimeCallback::trampoline, &binding)`
     (production `blockFrames = 256` = one grain per callback; any multiple
     works because `renderFloat` chunks by 256); keep the runtime's device
     clock aligned with `Ps4AudioOutClock` (the feeder reports each 256-frame
     chunk it renders).
   - On open with **no audio track** (movie 51 `T_FAM_RULE_CUTIN`):
     `clock.markUnavailable("movie has no audio track")`; `VideoPlayer`
     already falls back to wall clock (verified).
   - Play/pause: `clock.setPlaying(true/false)` (paused callback renders
     silence and freezes the clock).
   - Seek: `clock.onSeek(t)` then `feeder.restart(t, true)` (re-arms priming
     trim for replay) or `feeder.seek(t)` + `feeder.clearRepayment()`.
   - Close/next movie: detach source, stop feeder, close runtime; call
     `clock.onSeek(0)` for the next anchor.
   - Video vs audio end: logo video is 40.541667 s, audio grains end at
     40.544000 s (+112 frames = 2.33 ms). Stop/detach audio once the video
     reaches Ended (or when `feeder.atEnd()`), otherwise the device keeps
     emitting the tail grain silence and accrues clock debt.
3. **Independent reviewers**: a47 (FDK decoder parity) and a33 (full stack
   review) can re-run `tools/ps4/fix05/agent10/extract_audio_pcm.py` then
   `dg_movie_audio_tests` + `dg_movie_audio_runtime_tests` with
   `DG_MOVIE_AUDIO_PCM_DIR` on their RDPs; once `agent-44/fix05` is pushed,
   wire the adapter and run the same 35-check runtime parity test against the
   FDK output (expect ≤4 LSB vs ffmpeg per a47/a53, so tolerance should be
   relaxed from exact-match to ≤4 LSB if comparing against ffmpeg, while the
   feeder path itself remains bit-exact for a fixed source).
4. **Console/CI**: rebuild on the Orbis toolchain / Linux workflow with
   `tests/video` in the root build, then verify on PS4 hardware with
   `sceAudioOut` (audio audibility + A/V sync on logo and movie0, plus movie
   51 wall-clock). Not possible on this Windows RDP — console PENDING.
