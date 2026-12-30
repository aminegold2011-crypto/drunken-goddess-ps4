# Host real audio/video playback path (p74)

Status: **host verified** on Windows (`dg_host_av_tests`: `checks=326
failures=0`; CLI smoke runs on real converted assets in
`C:\dgps4-cache\host_av`). **Console-PENDING**: no PS4 hardware execution is
claimed here; the PS4 decode, audio-out and timing backends are owned by
p25/p26/p63/p64 and reuse the interfaces documented in
[PS4-facing interfaces](#ps4-facing-interfaces).

This document describes the host playback path added by task **p74**:

- real H.264/AAC MP4 movie decode behind `dg::video::VideoSource` (FFmpeg CLI
  rawvideo pipe), plugged into the existing `VideoService`/`AvRuntime` flow;
- real movie AAC-LC 48 kHz stereo audio decode into a float `AudioClip` and a
  seekable `MovieAudioStream` voice in the movie `Mixer`, used to feed the
  audio-master clock (`AudioMasterClock`) so video presentation tracks decoded
  audio samples;
- real converted PCM audio packs (`audio.dgpack`, `audio_se.dgpack`,
  `audio_bgm.dgpack`, `audio_voice.dgpack`) through `AssetRegistry` ->
  `AudioService` -> `CueController` -> `Mixer`: streaming BGM with 2-slot
  crossfade and fade-in, one-shot/looping SE pool, voice queue with BGM ducking,
  pause/resume, stop-all and per-asset control per the recovered cue manifest
  (`data/audio/audio_cue_manifest.json`, documented in
  [audio_service.md](audio_service.md));
- deterministic mixing of movie + cue audio to a clamped float stereo buffer,
  WAV capture (`--wav` / `--wav-float`), frame-upload capture/hashing and
  key=value CLI diagnostics.

No stub decode hook takes part in this host path. Every movie frame and every
audio sample played by `HostAvPlayer` / `dg_host_av_cli` is decoded from a real
asset file by FFmpeg or unpacked from a real `.dgpack` by `AssetRegistry`.

## What is real, host-only, and console-PENDING

| Item | Host implementation | Status |
| --- | --- | --- |
| MP4 video decode | `dg::video::HostMp4VideoSource` via `ffmpeg -f rawvideo` pipe (RGBA8/YUV420p/NV12) | Verified on real converted movies 00/01/04/51 and synthetic H.264 fixture |
| Movie AAC audio decode | `dg::host_av::decodeHostMovieAudioToClip` via `ffmpeg -f s16le -ac 2 -ar 48000 pipe:1` | Verified: exact frame counts 52,000 / 112,000 / 481,600 for movies 00/01/04; non-silent synthetic tone movie; release bundle tracks are silent (see Findings) |
| Video presentation / A/V sync | `dg::runtime::AvRuntime` + `dg::avsync::PresentationScheduler` + `AudioMasterClock` + `ManualPlatformTimer` | Verified: 0 drift, 0 stall fallbacks on audio-bearing movies; wall/platform fallback on silent movie_51 |
| Frame upload contract | `dg::host_av::HostFrameCapture` implementing `VideoFrameUploader` | Verified: frame size/format validation, FNV-1a frame hashes, mean luma, 301 unique frames for movie_04 |
| Cue audio (BGM/SE/Voice) | `AudioService` + `AssetRegistryCueAssetProvider` + `CueController` + `Mixer` on real packs | Verified: 10/10 cue command results ok, duck 0.398 -> 1.0, crossfade, loop, stop |
| BGM loop past clip duration | `bgm-loop` CLI: `bgm/bgm150_2` (60,923 ms) stepped 62 s | Verified: still active at 62 s, tail peak 0.151952, no finish/stop events |
| WAV capture | `dg::audio::WavStreamWriter` (`--wav` PCM16, `--wav-float` float32) | Verified: 177,600-frame cue mix (-22.7 dB mean / -8.7 dB max), non-silent synthetic tone (-24.1 / -21.0 dB) |
| PS4 decode/audio-out/timing | Not in this task | **Console-PENDING** (p25/p26/p63/p64) |

## Backend and exact tool versions

Host build/test machine (Windows RDP agent-58):

| Tool | Version / identity |
| --- | --- |
| OS | Windows (x64) |
| Compiler | `C:\mingw64\bin\g++.exe` — g++ (x86_64-posix-seh-rev2, Built by MinGW-Builds project) **14.2.0** |
| CMake | **3.31.6** |
| Ninja | **1.13.2** |
| Python | **3.12.10** |
| FFmpeg | **9.1-essentials_build-www.gyan.dev**, built with gcc 16.2.0 (Rev6, Built by MSYS2 project); `C:\ProgramData\Chocolatey\bin\ffmpeg.exe`; SHA-256 `aa4f9e230c1de30a907ad17ea8742249ef93252eaa3bfa50e8c334f6c19b69f9` |
| FFprobe | **9.1-essentials_build-www.gyan.dev**, built with gcc 16.2.0 (Rev6, Built by MSYS2 project); SHA-256 `64cb0ee3c10fd6f8e15d0a389bc5b66ce351aa7d0a905eb23ae8e6fec959cff6` |

FFmpeg is invoked as an external process (no libav* link dependency):

- Probe (`HostMp4VideoSource::open`):
  `ffprobe -v error -select_streams v:0 -show_entries stream=codec_name,width,height,r_frame_rate,avg_frame_rate,nb_frames,duration,pix_fmt:format=duration -of json <mp4>`
  — frame count from `nb_frames`, falling back to `llround(duration * fps)`.
- Video decode:
  `ffmpeg -v error -nostdin -i <mp4> -map 0:v:0 -an -sn -dn -f rawvideo -pix_fmt <rgba|yuv420p|nv12> -fps_mode passthrough pipe:1`
  — one frame per `readFrame()` call in presentation order; backward
  random access restarts the child and skips forward (exact frame indexing).
  `backendName()` is `host-ffmpeg-cli-mp4`, `isHardwareAccelerated()` is false.
- Movie audio decode:
  `ffmpeg -v error -nostdin -i <mp4> -map 0:a:0 -vn -sn -dn -f s16le -ac 2 -ar 48000 pipe:1`
  — converted to normalized float32 stereo at 48 kHz and stored in an
  immutable `dg::audio::AudioClip`.
- Process spawning (`runHostProcessCapture`): `CreateProcessW` + inherited
  stdout pipe on Windows, `fork`/`execv` + pipe fallback on POSIX; children are
  terminated and reaped on close (including when a decoder restarts or a
  `HostMp4VideoSource` is destroyed).

`ffmpeg`/`ffprobe` are resolved through `PATH` (or passed explicitly with
`--ffmpeg`/`--ffprobe`, or `HostMp4Options`). The host build requires the FFmpeg
CLI on the machine running playback/tests; tests print `SKIP ...` if it is
missing, and `dg_host_av_cli info` reports the detected versions.

## Asset staging (never committed)

Original/converted media are never committed to the repository. Real converted
assets are staged locally from the `bundle-uniform720-v1` GitHub release into
`C:\dgps4-cache\host_av` (override with `--cache-dir` or `DG_HOST_AV_CACHE`) by
`tools/host_av/prepare_host_av_cache.py`:

```powershell
python repo\tools\host_av\prepare_host_av_cache.py `
    --cache-dir C:\dgps4-cache\host_av `
    --packs audio,audio_se,audio_bgm,audio_voice `
    --movies 00,01,04,51
# verify only (no network if already staged):
python repo\tools\host_av\prepare_host_av_cache.py --cache-dir C:\dgps4-cache\host_av `
    --packs audio,audio_se,audio_bgm,audio_voice --movies 00,01,04,51 `
    --verify-only --json
```

The tool downloads into a temp file, verifies size and SHA-256 against the
release manifest / pack table, and only then moves files into place. Layout:

```text
C:\dgps4-cache\host_av\
  manifest.json                 dg.asset-manifest/1 (release asset manifest)
  packs\audio.dgpack            ME PCM tracks
  packs\audio_se.dgpack         SE PCM clips
  packs\audio_bgm.dgpack        streaming BGM tracks
  packs\audio_voice.dgpack      voice clips
  video\movie_XX.mp4            AssetRegistry loose video path
  app0\movies\movie_XX.mp4      prepared-movie app0 root (hardlink or copy)
  sha256_index.json             release hash index (optional)
```

Staged subset verified by `--verify-only --json` (`"verified": true`,
`"errors": []`):

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `manifest.json` | 1,111,625 | `2e4720f653ec92861d2d9f07afed606812882a5b48cb08c47b95482b79afd4c8` |
| `packs/audio.dgpack` | 5,059,540 | `cb812ca77c894fc3525578a0a7b2d17a96c6a6a5e5135c81b88bbdd3c6240fc6` |
| `packs/audio_se.dgpack` | 59,436,256 | `c742602eee4fd0e4bc6a0420fbaf94dafe388a83200af3d543b3e5186c9d2b48` |
| `packs/audio_bgm.dgpack` | 566,989,288 | `c3efdc891d4a4c15148b5487419d802f7d66fe2dba69840fd67f4dc3a4d8c378` |
| `packs/audio_voice.dgpack` | 358,782,048 | `fa7deddff917ab4554c27e6ef12089dfa5fca0b8acf1e8151772e3777296f3db` |
| `video/movie_00.mp4` | 129,552 | `2d677fa41f4a842f33502b3148766037e22ea1be4867f6e41b6a7b8b89925275` |
| `video/movie_01.mp4` | 331,536 | `5d57f5efb4da72881a7f9655278f424d59936911486e7ea345a6b86e62409c42` |
| `video/movie_04.mp4` | 12,888,287 | `1dd796b1bcd66983b9a33a9e6c935a0830f105efb7999a3bdde8a74cc5885117` |
| `video/movie_51.mp4` | 100,550 | `727efba09d16524dfac9f49d299e2d5b47a8e45a3c87c3fc7f6aa1cd72d992ac` |

`dg_host_av_cli info --cache C:\dgps4-cache\host_av` reports
`cache_usable=1`, both FFmpeg versions, and these file sizes.

### Real-asset finding: converted release movie audio tracks are silent

The `bundle-uniform720-v1` release bundle (manifest above) contains 85 converted
movies, 84 declaring an AAC 48 kHz stereo track and 1 without audio
(`movie_51`). Probing the staged real files:

- `movie_00` (26 frames @ 24 fps, 1.083333 s): AAC-LC stereo 48 kHz, 2,372
  bps, decoded **52,000 frames** = 1.083333 s; `ffmpeg -af volumedetect` on
  decoded PCM and on the WAV capture gives `mean_volume: -91.0 dB`,
  `max_volume: -91.0 dB` (digital silence).
- `movie_01` (56 frames @ 24 fps, 2.333333 s): AAC-LC stereo 48 kHz, 2,307
  bps, 112,000 decoded frames, `volumedetect` -91.0 dB (silent).
- `movie_04` (301 frames @ 30 fps, 10.033333 s): AAC-LC stereo 48 kHz, 2,277
  bps, 481,600 decoded frames, `volumedetect` -91.0 dB (silent).
- `movie_51` (42 frames @ 24 fps, 1.75 s): `has_audio=false`, no audio stream,
  0 decoded audio frames.

So the movie audio pipeline is exercised end-to-end on real files (real AAC
decode, exact sample counts, voice lifecycle, audio-master clock), but the
release bundle's converted tracks contain no audible signal. To verify
non-silent movie audio decoding/mixing, the test suite:

1. generates a synthetic H.264/AAC MP4 with a 440 Hz sine (`tests/host_av` —
   probes/decodes RGBA/YUV420p/NV12, verifies decoded audio peak > 0.05); and
2. runs `HostAvPlayer` on a synthetic 440 Hz AAC MP4 for movie key `00`
   (`app0RootOverride` / `--app0-root`), using the real prepared-manifest
   metadata and real cache packs while substituting only the app0 movie file:
   26 frames @ 24 fps, 52,000 audio frames, peak movie audio 0.089233, WAV
   `mean_volume -24.1 dB / max_volume -21.0 dB`.

Note: `analysis/video/prepared_movies_manifest.json` (`dgps4.prepared-movies.v1`,
85 movies, generated by `tools/ps4/prepare_movies.py`, task e10) describes the
newer prepared pack (`movies/movie_XX.mp4`) which is not published as a release
asset yet; the staged `bundle-uniform720-v1` files are what the release
provides. Comparing the two for the sampled keys:

| Key | Staged release (`bundle-uniform720-v1`) | e10 prepared manifest output | Prepared manifest input metadata |
| --- | --- | --- | --- |
| 00 | 129,552 B, 1280x720, `2d677fa4…`, AAC 2,372 bps silent | 1,265,876 B copy, 1320x600, `6a3a4002…` | audio 312,468 bps |
| 01 | 331,536 B, 1280x720, `5d57f5ef…`, AAC 2,307 bps silent | 331,536 B transcode, 1280x720, `5d57f5ef…` (same file) | audio 315,077 bps |
| 04 | 12,888,287 B, 1280x720, `1dd796b1…`, AAC 2,277 bps silent | 21,125,210 B copy, 1920x1080, `1340b9d7…` | audio 316,835 bps |
| 51 | 100,550 B, 1280x720, `727efba0…`, no audio | 653,777 B remux, 1920x1080, `3592f409…` | no audio |

So movie_01's e10 transcode output is byte-identical to the staged release file
and also carries a silent 2.3 kb/s AAC track even though its input metadata
reports ~315 kb/s; movie_00/04 e10 outputs are source copies (1320x600 /
1920x1080) that differ from the staged uniform-720 release files and should be
checked for audible audio once published/staged (their input metadata reports
~312–317 kb/s AAC). Metadata used by `VideoService`
(duration/fps/has_audio/app0 path) comes from `prepared_movies_manifest.json`
and matches the staged files' probed geometry and frame counts (the 720p staged
variants and 1080p/600p e10 outputs share frame count, fps and duration).

## Host A/V pipeline

### Construction and mount (`HostAvPlayer::init`)

`HostAvPlayerConfig` fields:

| Field | Default | Meaning |
| --- | --- | --- |
| `cacheRoot` | `C:/dgps4-cache/host_av` | Staged cache root (`manifest.json`, `packs/`, `video/`, `app0/`) |
| `repoRoot` | build-time repo root (`DG_HOST_AV_REPO_ROOT`) | Locates `data/audio/audio_*.json` and `analysis/video/prepared_movies_manifest.json` |
| `app0RootOverride` | empty | Test/debug override for the directory containing `movies/movie_XX.mp4` |
| `mp4` | `HostMp4Options{}` (`ffmpeg`/`ffprobe` from `PATH`, RGBA8) | FFmpeg executable paths and output pixel format |
| `blockFrames` | 800 | Stereo frames per deterministic step (48,000/60 = 800) |
| `frameSeconds` | `1.0/60.0` | Platform clock advance per step |
| `enableCueAudio` | true | Mount `AudioService` + cue packs |
| `verifyPackSha256` | true | Verify `.dgpack` SHA-256 on mount (`--no-pack-sha` disables for fast reruns) |

`init()`:

1. Mounts `AssetRegistry` on `cacheRoot` with `verify_pack_sha256 =
   config.verifyPackSha256`, `degrade_on_pack_failure = true`,
   `validate_loose_on_mount = false`, `load_resident = false`,
   `preload_on_mount = false`, `cache_budget_bytes = 96 MiB`. Degraded mount is
   deliberate: the cache holds a subset of the release manifest's packs, so
   missing packs do not abort mount; requested assets resolve from staged packs
   or fail closed as `asset unavailable`.
2. Creates `AudioService` if `enableCueAudio`, loads
   `data/audio/audio_cue_manifest.json` and `data/audio/audio_catalog.json`,
   attaches `AssetRegistryCueAssetProvider` (streaming BGM flag from the
   manifest; real PCM clips/streams from the packs), and initializes the
   mixer at 48 kHz stereo.
3. Initializes `AvRuntime` with the prepared movie catalog, `VideoServiceConfig`
   using `VideoBackendKind::Custom` + `sourceFactory = openHostMp4Source(...)`,
   `app0Root = <cache>/app0` (or `app0RootOverride`), and forces
   `AudioSyncMode::External` with `SchedulerExternalAudioClock` bound to the
   runtime's own `AudioMasterClock` (so `AudioService`/movie mixer rendering
   feeds the clock samples; `VideoService` is ticked against `ClockSource::Audio`).
4. Resets the deterministic `ManualPlatformTimer` to 0 and prepares the movie
   and cue audio buffers (`blockFrames * 2` floats).

### Movie preload and decode

`preloadMovie(key, options)` calls `AvRuntime::preloadMovie` (catalog lookup,
app0 path resolution, `VideoService` preload -> `HostMp4VideoSource` probe/open,
frame 0 upload) and then:

- if the prepared movie declares `has_audio`: decodes the MP4's first audio
  stream to a 48 kHz stereo float `AudioClip`; failure to decode a declared
  audio track fails preload (no silent fallback to a bogus audio timeline);
  records `movieAudioDecodeFrames` and `movieAudioTrimFrames = decodedFrames -
  round(videoDuration * 48000)` (0 for movies 00/01/04);
- if the movie has no audio track (`movie_51`): leaves the clip empty;
  `AvRuntime`/`VideoService` then use the platform/wall timeline and
  `platform_fallback_updates` accounts for it.

### Deterministic pump and A/V sync (`HostAvPlayer::stepFrame`)

Each call advances exactly one step (`frameSeconds`, default 1/60 s):

1. `timer_.advance(frameSeconds)` on `ManualPlatformTimer`.
2. If the A/V runtime is running (`av_.isRunning()`), renders 800 movie-mixer
   stereo frames via `av_.renderAudio(movieBuffer_.data(), frames)`, which
   pulls the `MovieAudioStream` voice and reports rendered sample frames to
   `AvRuntime`'s `AudioMasterClock` (audio-driven clock updates). While paused,
   this step is skipped: the movie buffer is zeroed and the clock/sample
   position freezes (the movie voice stays allocated for resume).
3. Renders 800 cue stereo frames from `AudioService::render` when cue audio is
   enabled (independent of movie state; `bgm-loop` and `cues` modes use this).
4. Sums movie + cue per sample, clamps to `[-1, 1]`, tracks
   `clippedOutputSamples`, peaks (`peakMovieAudio`, `peakCueAudio`,
   `peakMixed`) and exposes the last buffer via `lastMixedAudio()`.
5. Calls `av_.tickFrame()`: the presentation scheduler advances the video
   player against the audio clock (or the platform timer for silent movies),
   uploads the selected frame through `VideoFrameUploader` (here
   `HostFrameCapture`), and reports presentation/loop/end/position state.
6. Refreshes stats (`AudioMasterClock` drift/residual/clock-update counters,
   `VideoService` audio/wall-driven counters, presentation counts) and
   maintains the movie audio voice:
   - `play()` starts a `MovieAudioStream` voice from frame 0 (or avoids
     restarting an already active voice); infinite loop (`loopCount < 0`)
     sets `loop=true` on the streaming voice;
   - finite loops (`loopCount >= 0`) restart the voice at
     `round(videoPositionSeconds * 48000)` when `videoLoops` increments;
   - `seek(seconds)` stops/restarts the voice at the target sample frame
     (`llround(pos * 48000)`) with the current loop mode;
   - end/stop/skip/error stops the voice; `stop()` also releases the decoded
     movie clip and clears decode stats (call `preloadMovie` again to replay);
   - `pause()` leaves the voice allocated; rendering is skipped while paused.

`cueResults()` holds command results (`AudioCommandResult`) for the current
step and is reset on the next step — consumers must collect results after each
`stepFrame()`. `cueEvents()` (`AudioServiceEvent`: `BgmStarted`,
`BgmFinished`, `BgmStopped`, `SeStarted`, `SeFinished`, `SeStopped`,
`VoiceStarted`, `VoiceStopped`, etc.) accumulate until
`clearCueEvents()` is called; the CLI collects events every step and clears
them.

### Transport, skip, loop, rate

- `play(fadeInSeconds = -1)`: starts/resumes the video player; `-1` keeps the
  preloaded `PlaybackOptions::fadeInSeconds`; real movie audio voice starts at 0.
- `pause()` / resume via `play()`: `AvRuntime::pause()` + scheduler pause;
  paused steps do not advance clock/position and do not pull movie audio.
- `skip()` is `stop()`: stops the video immediately and stops/releases movie
  audio (equivalent to the original video stop path; no fade).
- `seek(seconds)`: `AvRuntime::seek` + restart movie voice at target frame;
  drift/residual counters track any correction.
- `setLooping(bool)`, `setLoopCount(int)` (`-1` = infinite; `N` = initial play
  plus `N` repeats), `setPlaybackRate(double)` (finite > 0, forwarded to
  `AvRuntime`; the movie audio voice itself is not resampled by this host
  pump — rate changes affect the video presentation clock, documented as a
  host limitation).

### Cue audio semantics

`HostAvPlayer` forwards cue requests into `AudioService`'s lock-free command
ring (`playAsset`, `playBgm`, `playSe`, `playVoice`, `stopBgm`, `stopAllBgm`,
`setBgmPaused`, `stopSe`, `stopAllSe`, `stopVoice`, `stopAllVoices`,
`setBusGain`, `setMasterVolume`). Exact cue behavior lives in the existing
`CueController`/`AudioService` and its manifest (not reimplemented here):

- BGM: 2 slots (A/B), default fade-in 100 ms, crossfade 400 ms, streaming
  voices for long tracks; pause/resume per slot;
- SE: one-shot or looping (`LoopMode::ForceLoop`), pooled voices, stop by
  `playbackId`; clips like `se/ClickButton`, `se/ExpGauge_Loop` (625 ms);
- Voice: queued voice channel; BGM duck gain 0.398, 50 ms attack, 250 ms
  release; `stopVoice` restores gain 1.0 after release;
- stop-all BGM/SE/voices with optional fade;
- asset resolution: cue names or direct asset ids (`bgm/bgm150_2`,
  `bgm/bgm140`, `voice/BAR_F_NEXTBATTLE_PHASE000_000`, ...) resolved through
  `audio_catalog.json` / `audio_cue_manifest.json` to pack entries.

## PS4-facing interfaces

The host glue (`src/host_av/*`, `src/video/host_mp4_source.*`) is **excluded
from PS4 builds**: `src/host_av/CMakeLists.txt` returns early under
`DG_TARGET_PS4`; `src/video/CMakeLists.txt` only adds `host_mp4_source.cpp`
when `NOT DG_TARGET_PS4`. PS4 keeps using the same contracts with Orbis
backends:

| Interface | Header | Host implementation (p74) | PS4 counterpart / owner |
| --- | --- | --- | --- |
| `dg::video::VideoSource` | `src/video/video_source.h` | `HostMp4VideoSource` (`open/close/isOpen/info/readFrame/backendName/isHardwareAccelerated`) | `Ps4VideoDecodeSource` + `Ps4VideoDecodeHook` (OpenH264/hardware path, p25/p63) |
| `VideoServiceConfig::sourceFactory`, `VideoBackendKind::Custom` | `src/runtime/video_service.h` | `makeHostMp4UrlFactory` / `openHostMp4Source` returning `VideoSource` | PS4 video service supplied by p25/p63 |
| `dg::video::VideoFrameUploader` | `src/video/video_uploader.h` | `HostFrameCapture` (validates `VideoFrameView`, FNV-1a hash, luma) | PS4 GNM texture uploader/renderer (p34/p63/p64) |
| `dg::runtime::AvRuntime` + `AvRuntimeConfig` | `src/runtime/av_runtime.h` | Constructed by `HostAvPlayer::init` with `AudioSyncMode::External` and `SchedulerExternalAudioClock` | PS4 app/runtime integration (p26/p63/p64) |
| `dg::avsync::AudioMasterClock`, `PresentationScheduler`, `PlatformTimer` | `src/avsync/*.h` | `ManualPlatformTimer` deterministic 1/60 s steps; `AudioMasterClock` fed by `renderAudio` | PS4 platform timer / AudioOut sample clock (p26/p64) |
| `dg::audio::AudioService` + `renderCallback` | `src/audio_service/audio_service.h` (see [audio_service.md](audio_service.md)) | Rendered directly in-process (`AudioService::render`, 48 kHz stereo, 800 frames/step) into `HostAvPlayer` mix buffer/WAV | `Ps4AudioRuntime::openWithCallback` / AudioOut backend (p26/p64; see [ps4_audio_runtime.md](ps4_audio_runtime.md)) |
| `dg::audio::AudioStream` / `Mixer` voices | `src/audio/audio_stream.hpp`, `mixer.hpp` | `MovieAudioStream` over decoded `AudioClip`; looping/seek voice lifecycle | Same mixer/stream contracts on PS4; movie audio source feeds the mixer from decoded AAC (p26/p64) |
| `AssetRegistry` + `AssetRegistryCueAssetProvider` | `src/assets/asset_registry.h`, `src/audio_service/*` | Mounts staged `.dgpack` cache; reads real PCM/streams | PS4 mounts the same packs from `/app0/assets` (or package mounts), no code change to cue logic |
| `HostAvPlayer` / `dg_host_av_cli` | `src/host_av/*` | Host-only reference wiring + deterministic test harness | PS4 replaces host glue with platform loop/device setup; no host FFmpeg CLI dependency on console |

Key seam details:

- **Video**: `VideoService` owns a `VideoSource` created through
  `sourceFactory` and ticks a `VideoPlayer`; the player selects frame
  `floor(position * fps)` and passes a `VideoFrameView` to
  `VideoFrameUploader::upload`. `HostMp4VideoSource` returns actual decoded
  pixels in `PixelFormat::Rgba8`, `Yuv420p` or `Nv12` and exposes frame counts
  from `ffprobe` (`nb_frames` or duration*fps). `HostFrameCapture` checks
  dimensions/stride/size/format and hashes the full frame bytes.
- **Sync**: `AvRuntime::renderAudio` is the only path that feeds the audio
  clock; `AvRuntime::tickFrame` reports frames and advances video. With
  `AudioSyncMode::External`, audio render updates drive the clock
  (`ClockSource::Audio`); a movie without an audio track automatically falls
  back to platform time (verified with movie_51). This is the same scheduler
  logic PS4 uses; only the clock source (AudioOut samples vs. deterministic
  step) and timer implementation differ.
- **Cue audio**: host and PS4 share `AudioService`, `CueController`, `Mixer`,
  manifests and pack provider. The host calls `AudioService::render` per step;
  the PS4 backend obtains the same render callback through
  `Ps4AudioRuntime::openWithCallback` and submits the mixed float buffer to
  the Orbis audio out backend. Movie audio on host lives in its own `Mixer`
  and is summed with the cue mix; on PS4 the movie audio voice can be routed
  into the same `AudioService` render callback (p26/p64 decide final routing
  while preserving this sample contract: 48 kHz stereo interleaved float,
  800 frames per 60 Hz step).

## Build and test

Root build (host, MinGW g++ 14.2.0 + Ninja):

```powershell
cmake -S repo -B build-p74 -G Ninja `
  -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe `
  -DCMAKE_C_COMPILER=C:/mingw64/bin/gcc.exe `
  -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON
cmake --build build-p74 --target dg_host_av_tests dg_host_av_cli
.\build-p74\bin\dg_host_av_tests.exe
# -> dg_host_av_tests: checks=326 failures=0 (with staged cache + FFmpeg)
ctest --test-dir build-p74 -R "^dg_host_av_tests$" --output-on-failure
```

Standalone test build (no root module set; `tests/host_av/CMakeLists.txt`
pulls in the required `src/*` subdirectories, disables their nested tests):

```powershell
cmake -S repo/tests/host_av -B build-p74-standalone -G Ninja `
  -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DCMAKE_BUILD_TYPE=Release
cmake --build build-p74-standalone --target dg_host_av_tests
.\build-p74-standalone\dg_host_av_tests.exe
```

Root `CMakeLists.txt` adds `src/host_av` after `src/runtime`, adds
`tests/host_av` when tests are enabled and not targeting PS4, and lists
`dg_host_av`, `dg_host_av_cli`, `dg_host_av_tests` in `_dg_required_targets`.
`src/video/CMakeLists.txt` adds `host_mp4_source.cpp` only when
`NOT DG_TARGET_PS4`; PS4 builds skip `dg_host_av` with a status message.
`tools/host_av/prepare_host_av_cache.py` is a deterministic Python 3 stdlib
tool (no third-party packages).

### Test coverage (`tests/host_av/host_av_tests.cpp`, 326 checks)

Unit tests (no cache required; FFmpeg-dependent parts skip with `SKIP ...`):

- `HostFrameCapture`: RGBA8/YUV420p/NV12 uploads, stride/size/format rejection,
  bad view failures, FNV-1a hash stability, mean luma, frame index recording,
  reset, `onVideoClosed`.
- `MovieAudioStream`: seek/read/rewind/EOF behavior over an `AudioClip`.
- `loadHostWavFileToClip`: real WAV fixture written with `WavStreamWriter`
  (PCM16/float parsing) and read back.
- `HostMp4VideoSource` / `probeHostMp4`: synthetic libx264/AAC MP4 (64x48,
  10 fps, 6 frames, 440 Hz sine) — probe values, RGBA8 decode, sequential
  frames, backward random access (decoder restart), forward skip, out-of-range
  error, YUV420p/NV12 frame sizes, missing-file errors, audio decode peak
  > 0.05, no-audio-stream MP4 fails decoding (no empty-clip fallback).
- Missing-cache `HostAvPlayer`: `hostAvCacheLooksUsable` false, init fails
  with a clear error, `preloadMovie` fails cleanly.

Real-asset tests (`testHostPlayerRealAssets`, skipped cleanly if cache not
staged or FFmpeg missing; cache is not committed):

1. Real streaming BGM `bgm/bgm150_2` (slot A) -> peak > 0.01, pause -> peak
   0, resume -> peak > 0.01, activeBgm stays 1.
2. Real one-shot SE `se/ClickButton` -> playback id, peak > 0.01, finishes
   (activeSe 0).
3. Real looping SE `se/ExpGauge_Loop` (`ForceLoop`, 625 ms) still active and
   audible after 1.1 s; `stopSe` clears activeSe.
4. Real voice `voice/BAR_F_NEXTBATTLE_PHASE000_000` -> BGM duck factor 0.398;
   `stopVoice` -> activeVoice 0 and duck factor > 0.99 after release.
5. Real BGM crossfade `bgm/bgm140` (slot B) -> activeBgm 1, peak > 0.01;
   `stopAllBgm(0)` -> activeBgm 0, peak 0.
   Totals: 10/10 cue command results ok, event counts (BgmStarted 2,
   BgmStopped 2, SeStarted 2, SeFinished 1, SeStopped 1, VoiceStarted 1,
   VoiceStopped 1), playOk 5, failures 0, renderExceptions 0, dropped 0.
6. Real `movie_00` (26 frames, 1280x720@24, 52,000 decoded audio frames):
   preload/play to `Ended` in 65 steps, position/audio seconds 1.083333,
   audio-driven clock updates 65, platform fallbacks 0, drift <= 1e-6, 26
   captured uploads (unique hashes 26, last index 25), 1280x720x4 frame bytes,
   last luma > 0.1, first/last hashes differ, peak movie audio 0 (release AAC
   track silent as documented).
7. Real silent `movie_51` (42 frames, 1.75 s, no audio track, 1280x720@24):
   preload/play to `Ended` in 105 steps, platform fallback updates 105,
   wall-driven video updates 105, audio-driven updates 0, 42 additional
   uploads, last index 41.
8. Real `movie_04` (301 frames, 1280x720@30, 10.033333 s, 481,600 decoded
   audio frames): preload/play to `Ended` in 602 steps, position/audio
   10.033333, 602 audio-driven clock updates, platform fallbacks 0, drift
   <= 1e-6, audioFramesRendered delta 481,600, 301 additional captures (last
   index 300), unique hashes >= 301, peak movie audio 0 (silent release track).

Synthetic tone movie test (`testHostPlayerSyntheticToneMovie`): uses real
cache/staged packs with `app0RootOverride` to a generated 320x180@24 H.264 +
440 Hz AAC MP4 under key `00` (real prepared metadata) and verifies:

- full playback: 65 steps, 52,000 decoded frames, drift <= 1e-6, peak movie
  audio > 0.05, peak mixed > 0.05, 26 captures @ 320x180, no cue audio;
- pause/resume: paused steps freeze clock/audio frame counts and movie peak 0;
  resume continues from the frozen position with audible movie audio;
- seek(0.5): position near 0.5 s, audible movie audio after seek, capture frame
  index 12–16, drift <= 1e-3;
- finite loop (`loopCount = 1`): 130 steps to `Ended`, 1 video loop, 51
  capture uploads after preload (frame 0 preloaded, then 51 presented),
  104,000 additional audio frames, movie audio restarted and peak > 0.05, voice
  inactive after end.

## CLI: `dg_host_av_cli`

Target `dg_host_av_cli` (built from `src/host_av/host_av_cli.cpp`, links
`dg_host_av`). All output is stable `key=value` lines on stdout; errors are
`error=<message>` on stderr with non-zero exit code. Default `--cache` is
`DG_HOST_AV_CACHE` if set, else `C:/dgps4-cache/host_av`; `--repo` defaults to
the build-time repo root.

```text
usage: dg_host_av_cli <info|movie|cues|bgm-loop> [options]
  info [--cache DIR] [--repo DIR]
  movie <key> [--loop] [--loop-count N] [--fade-in S]
      [--max-seconds S] [--wav out.wav] [--wav-float] [--no-cue]
  cues [--wav out.wav]
  bgm-loop [--seconds S]
common: [--cache DIR] [--repo DIR] [--ffmpeg PATH] [--ffprobe PATH]
        [--app0-root DIR] [--block-frames N] [--no-pack-sha]
```

- `info`: prints `mode=info`, `cache_usable`, detected `ffmpeg`/`ffprobe`
  version lines, and sizes for `manifest.json`, the four audio packs, and
  movies 00/01/04/51.
- `movie <key>`: enables cue audio unless `--no-cue`; preloads the movie with
  `PlaybackOptions` (`--fade-in`, `--loop` = infinite `loopCount=-1`,
  `--loop-count N`), plays until `Ended`/`Idle`/`Error` or `--max-seconds`
  (default 30 s, 5 s for infinite loop), stepping 1/60 s. Prints movie
  metadata, play/preload result, `ended`, final video/audio positions,
  `final_clock_master`, `movie_has_audio_track`, `movie_audio_frames`,
  `movie_audio_decode_frames`, `movie_audio_trim_frames`,
  `movie_audio_voice_active`, `video_info`, all `HostAvStats` counters/peaks,
  `capture_*` diagnostics (uploads, unique hashes, repeated uploads, first/last
  hashes, last frame index/geometry/luma/RGBA0), and `--wav`/`--wav-float`
  output (`wav_path`, `wav_frames`, `wav_sample_rate`).
- `cues`: runs the 7-phase real cue scenario (streaming BGM start/pause/resume,
  one-shot SE, looping SE > clip length, voice + ducking, BGM crossfade,
  stop-all) for 222 steps (~3.7 s) and prints per-phase ok/asset/slot/peaks,
  result and event counts, cue service stats, and optional WAV.
- `bgm-loop`: plays `bgm/bgm150_2` for `--seconds` (default 61.5 s, i.e. past
  its 60,923 ms clip) and reports `active_bgm_after_duration`, `tail_peak`,
  `bgm_started_events`, `bgm_finished_events`, `bgm_stopped_events`.

Example real-asset runs (agent-58, Windows, staged cache):

```powershell
.\build-p74\bin\dg_host_av_cli.exe info --cache C:\dgps4-cache\host_av

.\build-p74\bin\dg_host_av_cli.exe cues --cache C:\dgps4-cache\host_av `
    --wav C:\Users\RDP\AppData\Local\Temp\opencode\p74\cues.wav

.\build-p74\bin\dg_host_av_cli.exe movie 00 --cache C:\dgps4-cache\host_av `
    --max-seconds 5 --wav C:\Users\RDP\AppData\Local\Temp\opencode\p74\movie00.wav

.\build-p74\bin\dg_host_av_cli.exe movie 51 --cache C:\dgps4-cache\host_av `
    --no-cue --max-seconds 5

.\build-p74\bin\dg_host_av_cli.exe movie 04 --cache C:\dgps4-cache\host_av `
    --no-cue --max-seconds 15 `
    --wav C:\Users\RDP\AppData\Local\Temp\opencode\p74\movie04.wav

.\build-p74\bin\dg_host_av_cli.exe bgm-loop --cache C:\dgps4-cache\host_av `
    --seconds 62.0
```

Recorded results:

| Run | Key results |
| --- | --- |
| `info` | `cache_usable=1`, FFmpeg/FFprobe 9.1 versions, file sizes matching staging table |
| `movie 00` | `play_ok=1`, `ended=1`, `final_video_state=Ended`, `final_video_position=1.083333`, `final_audio_seconds=1.083333`, `video_info=1280x720@24.000000 frames=26`, `steps=65`, `video_frames_presented=25`, `video_ends=1`, `audio_frames_rendered=52000`, `audio_driven_clock_updates=65`, `platform_fallback_updates=0`, `stall_fallbacks=0`, `hard_resyncs=0`, `video_audio_driven_updates=65`, `max_abs_drift_seconds=0.000000`, `movie_audio_decode_frames=52000`, `movie_audio_trim_frames=0`, `peak_movie_audio=0.000000`, `capture_uploads=26`, `capture_unique_frame_hashes=26`, `capture_last_frame_index=25`, `capture_last_mean_luma=0.328373`, `wav_frames=52000` |
| `movie 01` (`--no-pack-sha`) | `play_ok=1`, `ended=1`, `movie_audio_frames=112000`, `final_video_position=2.333333`, `video_info=1280x720@24.000000 frames=56`, `steps=140`, `video_frames_presented=55`, `audio_frames_rendered=112000`, `audio_driven_clock_updates=140`, `max_abs_drift_seconds=0.000000`, `capture_uploads=56`, `capture_unique_frame_hashes=35`, `capture_last_frame_index=55`, `capture_last_mean_luma=0.578547` |
| `movie 04` (`--no-pack-sha`) | `play_ok=1`, `ended=1`, `movie_audio_frames=481600`, `final_video_position=10.033333`, `video_info=1280x720@30.000000 frames=301`, `steps=602`, `video_frames_presented=300`, `audio_frames_rendered=481600`, `audio_driven_clock_updates=602`, `max_abs_drift_seconds=0.000000`, `capture_uploads=301`, `capture_unique_frame_hashes=301`, `capture_last_frame_index=300`, `capture_last_mean_luma=0.283931` |
| `movie 51` (`--no-cue`) | `play_ok=1`, `movie_has_audio_track=0`, `ended=1`, `final_video_position=1.750000`, `final_audio_seconds=0.000000`, `video_info=1280x720@24.000000 frames=42`, `steps=105`, `video_frames_presented=41`, `video_audio_driven_updates=0`, `video_wall_driven_updates=105`, `platform_fallback_updates=105`, `max_abs_drift_seconds=0.000000`, `capture_uploads=42`, `capture_last_frame_index=41`, `capture_last_mean_luma=0.616651` |
| `movie 00 --loop --max-seconds 3` (`--no-cue --no-pack-sha`) | `ended=0`, `final_video_state=Playing`, `final_video_position=0.833333`, `final_clock_master=audio-samples`, `steps=180`, `video_frames_presented=72`, `video_loops=2`, `video_ends=0`, `audio_frames_rendered=144000`, `max_abs_drift_seconds=0.000000`, `movie_audio_voice_active=1`, `capture_uploads=73`, `capture_unique_frame_hashes=26`, `capture_repeated_uploads=47` |
| `movie 00 --loop-count 1/2` | `loop-count 1`: 130 steps, 1 loop, 104,000 audio frames, 52 uploads (repeated 26); `loop-count 2`: 195 steps, 2 loops, 156,000 audio frames, 78 uploads (repeated 52); both end with `video_ends=1` |
| `movie 00` synthetic 440 Hz AAC via `--app0-root` (`--no-cue --no-pack-sha`) | `play_ok=1`, `movie_has_audio_track=1`, `movie_audio_frames=52000`, `ended=1`, `steps=65`, `peak_movie_audio=0.089233`, `peak_mixed=0.089233`, `movie_audio_decode_frames=52000`, `capture_uploads=26`, `capture_unique_frame_hashes=26`, `wav_frames=52000`; WAV volumedetect mean -24.1 dB, max -21.0 dB |
| `cues --wav` | `total_steps=222`, `result_ok=10`, `result_failed=0`, `events_total=10` (BgmStarted 2, BgmStopped 2, SeStarted 2, SeFinished 1, SeStopped 1, VoiceStarted 1, VoiceStopped 1), `bgm_play_ok=1` slot A `bgm/bgm150_2`, `peak_bgm_start=0.048784`, `peak_bgm_paused=0.000000`, `peak_bgm_resumed=0.142338`, `se_play_ok=1` `se/ClickButton` id 2 `peak_se=0.369335`, `active_se_after_finish=0`, `se_loop_play_ok=1` `se/ExpGauge_Loop` id 3 `se_loop_active_after_1_1s=1` `peak_se_loop_tail=0.366985`, `voice_play_ok=1` `voice/BAR_F_NEXTBATTLE_PHASE000_000` id 4 `active_voice_during=1`, `duck_factor_during_voice=0.398000`, `duck_factor_after_voice=1.000000`, `peak_voice_duck=0.149995`, `bgm2_play_ok=1` slot B `bgm/bgm140`, `peak_bgm_crossfade=0.155795`, `bgm_active_after_crossfade=1`, `bgm_active_after_stop=0`, `peak_after_stop=0.000000`, `max_cue_peak=0.369335`, `clipped_output_samples=0`, `cue_play_ok=5`, `cue_play_failures=0`, `cue_asset_unavailable=0`, `cue_commands_enqueued=10`, `cue_commands_applied=10`, `cue_commands_dropped=0`, `cue_render_exceptions=0`, `wav_frames=177600` (48 kHz stereo; volumedetect mean -22.7 dB, max -8.7 dB) |
| `bgm-loop --seconds 62.0` | `steps=3720`, `play_started=1`, `active_bgm_after_duration=1`, `tail_peak=0.151952`, `bgm_started_events=1`, `bgm_finished_events=0`, `bgm_stopped_events=0`, `peak_cue_audio=0.153142`, `cue_play_failures=0`, `cue_render_exceptions=0` (asset `bgm/bgm150_2` duration 60,923 ms, loop=true; `bgm/bgm140` 74,667 ms) |

## Console-PENDING items and unblock steps

These are explicitly **not** verified by p74 (host only):

1. **PS4 hardware decode path**: FFmpeg CLI is host-only. On PS4,
   `HostMp4VideoSource`/`host_mp4_source.cpp` is not built; p25/p63 must supply
   `Ps4VideoDecodeSource` (OpenH264/hardware decoder) behind `VideoSource` and
   `Ps4VideoDecodeHook`. Unblock: run the PS4 movie smoke (p25/p63) on console
   or ps4-remote; verify `VideoSource::readFrame` returns real decoded frames
   for `movie_00/04/51` and `VideoService` presents them.
2. **PS4 audio output and clock**: host renders 800 stereo frames into memory
   per deterministic step; PS4 must submit the same `AudioService` render
   callback (and movie audio) to real AudioOut via `Ps4AudioRuntime` (p26/p64)
   and drive `AudioMasterClock` from actual output sample counts. Unblock: on
   console, play a real BGM/SE/voice/movie and confirm audible output, clock
   master updates, and no underruns; compare WAV/hash captures if a debug path
   exists.
3. **PS4 GNM frame upload/color conversion**: host `HostFrameCapture` receives
   CPU RGBA8/YUV420p/NV12 frames (FFmpeg swscale); PS4 needs GNM texture
   upload/tiling and pixel format handling in the renderer (p34/p63/p64).
   Unblock: console render of movie_00/04 frames through the GNM uploader with
   hash or screenshot comparison.
4. **Non-silent real movie audio from the release bundle**: staged
   `bundle-uniform720-v1` movies 00/01/04 carry silent AAC tracks (verified
   -91 dB); only the synthetic 440 Hz AAC fixture validates non-silent movie
   audio mixing on host. Unblock: stage/publish the e10
   `analysis/video/prepared_movies_manifest.json` outputs (`movies/movie_XX.mp4`)
   — and fix/confirm the e10 transcode audio path, since movie_01's transcode
   output is already silent — then run `dg_host_av_cli movie 00 --app0-root
   <prepared_root> --wav ...`; verify non-zero `peak_movie_audio` and
   volumedetect on the WAV.
5. **Real-time pacing/jitter/underrun**: host is deterministic offline
   (`ManualPlatformTimer`, fixed 1/60 s steps); console playback must be
   validated for real-time scheduling, audio starvation/underrun handling and
   pause/seek latency.
6. **Playback-rate audio**: `setPlaybackRate` affects video presentation on
   host but does not resample the movie audio voice; if the game uses non-1.0
   rate for videos, PS4/audio must define resampling/pitch policy. Unblock:
   confirm whether any recovered movie cue uses playbackRate != 1 (prepared
   manifest/UE movie player defaults currently 1.0) and add resampling if
   needed.
7. **Seek cost on console**: host `HostMp4VideoSource` restarts the FFmpeg
   decoder for backward random access (fine for ≤973-frame prepared movies
   offline); PS4 decode hook should implement seek efficiently for cutscene
   skip/scrub if needed.

## Related documents and files

- [audio_service.md](audio_service.md) — cue manifest, BGM/SE/Voice rules,
  ducking/crossfade constants.
- [audio_conversion.md](audio_conversion.md) — original asset conversion and
  pack layout.
- [ps4_audio_runtime.md](ps4_audio_runtime.md),
  [PS4_AUDIO_BACKEND.md](PS4_AUDIO_BACKEND.md) — PS4 AudioOut/AudioService
  callback backend.
- `docs/ps4/video_playback.md` — PS4 video playback, GNM uploader, OpenH264
  decode hook.
- `src/host_av/host_av_player.{h,cpp}` — `HostAvPlayer`, `HostFrameCapture`.
- `src/host_av/host_movie_audio.{h,cpp}` — movie AAC decode, `MovieAudioStream`,
  WAV loader.
- `src/host_av/host_av_cli.cpp` — `dg_host_av_cli`.
- `src/video/host_mp4_source.{h,cpp}` — `HostMp4VideoSource`, probe,
  `runHostProcessCapture`.
- `tests/host_av/host_av_tests.cpp` + `tests/host_av/CMakeLists.txt`.
- `tools/host_av/prepare_host_av_cache.py` — cache staging/verification.
- `reports/tasks/p74.md` — task report with exact commands and evidence.
