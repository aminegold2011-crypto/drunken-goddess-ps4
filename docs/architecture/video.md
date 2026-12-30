# Video playback architecture and host frame sequencer

> **Historical wave 1-4 host module retained on `main`.** Not the final wave-5
> real video path; wave-5 work (`p25`, `p63`) is branch-only and console
> PENDING. Current status: [project_status.md](../project_status.md); release
> notes: [RELEASE_NOTES.md](../RELEASE_NOTES.md).

Status: implemented for the clean-room PS4 port (`src/video/`, `tests/video/`).
Owner task: `d11` (agent-32). No original game video files are stored in git;
synthetic test frames are generated at runtime in temporary directories.

## 1. Scope and design goals

The runtime needs one deterministic way to play:

- pre-decoded RGBA frame sequences (host tests, UI loops, small fallbacks);
- a simple uncompressed single-file container (`.dgfv`);
- original/transcoded movies on PS4 through a hardware or software decoder hook;
- audio-synchronised timing with seek, pause/resume, finite/infinite looping.

The playback core is platform independent C++17 with no external dependencies
and no threading. The host game loop calls `VideoPlayer::update(deltaSeconds)`
once per tick and receives explicit timing/drop/loop events. This makes host
timing tests fully deterministic and leaves the PS4 renderer/decode backend as
two narrow interfaces (`VideoSource` / `Ps4VideoDecodeHook` and
`VideoFrameUploader`).

## 2. Public interfaces (`src/video/`)

### 2.1 Types (`video_types.h`)

- `PixelFormat::Rgba8`: tightly packed `R,G,B,A`, row-major, top-left origin.
- `VideoInfo`: `width`, `height`, `fps`, `frameCount`, `format`;
  `durationSeconds() == frameCount / fps`; `strideBytes() == width * 4`;
  `frameBytes() == width * height * 4`; `valid()` rejects zero dimensions,
  zero frames, non-finite/non-positive fps and size overflow.
- `VideoFrameView`: non-owning RGBA frame passed to an uploader, including
  `stride`, `sizeBytes`, `frameIndex`, `frameTimestampSeconds` and
  `mediaTimeSeconds`.
- `PlaybackOptions`:
  - `loopCount`: extra repetitions after the first playthrough. `0` = play
    once, `N > 0` = repeat N extra times (N+1 playthroughs total), negative =
    loop forever (`-1` is the canonical infinite value).
  - `playbackRate`: finite `> 0` multiplier applied to wall-clock updates.
  - `autoplay`: open in `Playing` state instead of `Paused`.
  - `audioStallTimeoutSeconds`: if the audio clock is available+playing but
    stops advancing while updates keep arriving, fall back to the internal wall
    clock after this many playback seconds (`<= 0` disables the stall guard).
- `UpdateResult`: `framePresented`, `uploadFailed` (decode or upload failure),
  `looped`, `loopsCrossed`, `ended`, `frameIndex`, `droppedFrames`,
  `mediaTimeSeconds`, `clockSource` (`None`/`Wall`/`Audio`).
- `PlaybackStats`: cumulative counters for updates, presented frames, dropped
  frames, upload/decode failures, seeks, loops, audio/wall-driven updates,
  audio fallback/stall events, max/last audio drift.

### 2.2 Source / decode contract (`video_source.h`)

`VideoSource` is the frame supply interface:

```cpp
bool open(const std::string& uri, std::string* error);
void close();
bool isOpen() const;
const VideoInfo& info() const;
bool readFrame(uint32_t frameIndex, std::vector<uint8_t>& outRgba,
               std::string* error);
const char* backendName() const noexcept;
bool isHardwareAccelerated() const noexcept;
```

`readFrame` must produce exactly `info.frameBytes()` tightly packed RGBA8
bytes and must fail cleanly for out-of-range or truncated data.

### 2.3 Frame upload contract (`video_uploader.h`)

`VideoFrameUploader::upload(const VideoFrameView&, std::string* error)` receives
each newly presented frame. `onVideoClosed()` is called when the player closes
the video so GPU resources can be released. `MemoryFrameUploader` is the
headless reference implementation: it validates dimensions/format/stride/size,
repacks strided rows tightly, stores the RGBA bytes and records upload count,
last frame index and a FNV-1a 64-bit hash.

### 2.4 Audio clock (`audio_clock.h`)

`AudioClock` is optional; when `available() && isPlaying()` and its timeline is
advancing, its `mediaTimeSeconds()` is the playback master clock.

Contract:

- `mediaTimeSeconds()` is the authoritative audio timeline for the current
  playback epoch, starting at the open/seek position and advancing monotonically
  while audio plays. It **includes elapsed content time across loop
  repetitions** (10 s clip playing 12 s with one loop reads 12 s). A backend can
  compute this as `renderedSamples / sampleRate + epochOffset`.
- `onSeek(seconds)` is called on open/seek/replay; the backend repositions its
  audio cursor and subsequent values start from `seconds`.
- If `available()` is false or `isPlaying()` is false, the player uses its
  internal wall clock.

`HostAudioClock` is the host/test implementation: `setAvailable`,
`setPlaying`, `setMediaTime`, `advance(seconds)` (ignored unless
available+playing), `reset`, `onSeek`.

### 2.5 Player (`video_player.h`)

Lifecycle:

- `open(source, uri, options, uploader, audioClock, error)` takes ownership of
  the source, validates options/info/uploader, resets stats, puts the player in
  `Paused` at t=0 (or `Playing` with `autoplay`) and calls
  `audioClock->onSeek(0)`.
- `close()` notifies the uploader (`onVideoClosed`), closes/destroys the source
  and resets geometry/state; stats remain readable until the next `open()`.
- `play()` / `pause()` toggle playback. `play()` from `Ended` restarts at t=0
  with a fresh loop allowance.
- `seek(seconds)` clamps to `[0, duration]`, resets the timing/drop baseline,
  notifies the audio clock, increments `stats.seeks`, and moves `Ended` back to
  `Paused`. The target frame uploads on the next `update()` even while paused.
- `setLooping(bool)`, `setLoopCount(int)`, `setPlaybackRate(double)` adjust
  policy at runtime.
- `update(deltaSeconds)`:
  - non-finite delta is treated as 0 and recorded in `lastError()`; negative
    delta is clamped to 0;
  - when `Paused`, time does not advance, but a frame is uploaded if the
    current frame is pending (after open/seek/pause);
  - when `Playing`, `wallTime += delta * playbackRate`; if audio is usable the
    master timeline is the audio clock, otherwise the wall timeline;
  - timeline laps are computed as `floor((masterTime + eps) / duration)` where
    `eps = 1e-9 * duration`; crossing a lap boundary either increments
    `loopsCrossed`/`stats.loops` or ends playback depending on `loopCount` and
    the session loop count;
  - at end, the last frame of the final allowed lap is presented if it was not
    already displayed, `state` becomes `Ended`, `positionSeconds()` equals
    `duration`, and further `update()` calls return `ended=true` without extra
    uploads;
  - clip-local frame selection is
    `min(frameCount-1, floor(localTime * fps + 1e-6))`, clamped at `[0, duration)`;
  - a frame is uploaded when its index changes, after seek/open, after a loop
    boundary (even for a 1-frame looping clip), or when retrying a failed
    decode/upload. While paused, a failed upload is retried on the next update
    without advancing time.
  - dropped frames are counted from the difference in unwrapped frame ordinals
    relative to the previous successful presentation (skips across loop
    boundaries are included; seeks reset the baseline and are not counted as
    drops). Upload attempts while paused/resuming do not create false drops.

Audio sync and stall handling:

- While audio is authoritative, `stats.audioDrivenUpdates` increments and
  `lastAudioDriftSeconds = audioTime - wallTime` (wall timeline still advances
  in parallel so fallback is seamless). `maxAudioDriftSeconds` tracks the
  absolute maximum.
- If audio is available+playing but its timeline does not advance between
  updates, `audioStallSeconds` accumulates scaled update deltas. Once it exceeds
  `audioStallTimeoutSeconds`, the player switches to the wall clock, increments
  `audioStallFallbacks` once per stall and `audioFallbackUpdates` per fallback
  update. When audio advances again, it immediately becomes master again.
- If the audio clock is available but not playing, playback falls back to the
  wall clock and increments `audioFallbackUpdates`.
- `makeTimingReport()` renders a deterministic text report of geometry, options
  and all counters (used by tests and the committed timing report).

State machine:

```text
Closed --open--> Paused <--pause-- Playing --end--> Ended
                  |  --play-->   ^                     |
                  |              +-------play() (restart, fresh loop allowance)
                  +--seek/update uploads frame
Ended --seek(<duration>)--> Paused
```

## 3. Host backends (`host_sources.h/.cpp`)

### 3.1 Directory of pre-decoded frames

`openHostDirectorySource(dir, hints, error)` reads a directory of raw RGBA8
files. Two metadata paths are supported:

1. Optional manifest `sequence.dgseq` in the directory (authoritative if
   present):
   ```text
   DGFSEQ 1
   width=8
   height=6
   fps=25
   frames=300
   pattern=frame_%06u.rgba
   format=rgba8
   ```
   `pattern` and `format` are optional (`format` defaults to `rgba8`, only
   `rgba8` accepted). Unknown keys, malformed values, missing required keys
   (`width,height,fps,frames`) and wrong headers are rejected.
2. Caller `DirectoryFrameHints { width, height, fps, frameCount?, pattern? }`
   when no manifest exists. `frameCount = 0` auto-detects contiguous files from
   index 0 until the first missing index; explicit `frameCount > 0` requires
   every file to exist.

Frame files must be exactly `width * height * 4` bytes; sizes are validated at
open (fail-fast) and reads check short reads. `pattern` supports one
printf-style integer conversion (`%u`/`%d`, optional `0` zero-padding width);
default is `frame_%06u.rgba`.

### 3.2 DGFV uncompressed single-file container

`openDgfvFileSource(path, error)` reads `.dgfv` v1:
48-byte little-endian header followed by `frameCount` contiguous tightly packed
RGBA8 frames (`width * height * 4` bytes each) at `payloadOffset`.

| Offset | Size | Type | Field | Valid values |
| --- | --- | --- | --- | --- |
| 0 | 4 | bytes | magic | `DGFV` |
| 4 | 4 | u32 | version | `1` |
| 8 | 4 | u32 | headerSize | `48` |
| 12 | 4 | u32 | width | `> 0` |
| 16 | 4 | u32 | height | `> 0` |
| 20 | 4 | u32 | frameCount | `> 0` |
| 24 | 4 | u32 | fpsNumerator | `> 0` |
| 28 | 4 | u32 | fpsDenominator | `> 0` |
| 32 | 4 | u32 | pixelFormat | `0` = RGBA8 |
| 36 | 4 | u32 | flags | `0` |
| 40 | 8 | u64 | payloadOffset | `>= 48`, inside file |
| 48 | n | bytes | frames | `frameCount * width * height * 4` |

Validation rejects bad magic, unsupported version/header size/pixel format/flags,
zero dimensions/fps/frame count, overflowing dimensions/payload, `payloadOffset`
outside the file, and any file size not exactly
`payloadOffset + frameCount * frameBytes` (catches truncation and trailing
bytes). `writeDgfvFile()` writes valid v1 files for tests/tools;
`tools/video/dgfv.py` mirrors the same layout (`pack`, `info`, `verify`).

These raw formats are for host testing and small synthetic fixtures only. See
section 5 for why full 1080p raw frame sequences are not the PS4 delivery path.

## 4. PS4 hardware/software decode hook

### 4.1 Integration point

`ps4_decode_hook.h` defines:

- `Ps4DecoderConfig`: `streamUri`, `preferHardware`, `allowSoftwareFallback`,
  optional output surface size (`outputWidth/Height`), `outputFormat` (RGBA8),
  `decodeQueueDepth`.
- `Ps4DecodeCapabilities`: `hardwareDecodeAvailable`,
  `softwareDecodeAvailable`, `supportsSeek`, `outputsRgba8`, `detail`.
- `Ps4VideoDecodeHook`: `queryCapabilities()`, `open(config, &info, &error)`,
  `readFrame(frameIndex, &outRgba, &error)`, `close()`, `isOpen()`, `info()`,
  `backendName()`.
- `Ps4VideoDecodeSource`: `VideoSource` adapter that sets
  `config.streamUri = uri`, validates returned `VideoInfo`, checks exact frame
  byte counts, and forwards `isHardwareAccelerated()` from capabilities.
- `createPs4VideoDecodeHook()`: platform factory. It resolves the c09
  selection policy and returns the real FFmpeg software decode hook when it
  is compiled in, otherwise `nullptr` (no fake decoding).
  `queryPs4VideoBackendAvailability()` reports which decoder was built; the
  explicit selection overload returns a non-null error-reporting hook whose
  `open()` fails with the selection reason when no backend resolves.

`VideoPlayer` stays unchanged on PS4:

```cpp
auto source = createPs4VideoDecodeSource(createPs4VideoDecodeHook(), config);
player.open(std::move(source), streamUri, options, ps4Uploader, audioClock, &err);
```

### 4.2 What the PS4 implementation must do

The exact PS4 decoder API is intentionally **not assumed here**; task `c09`
(`docs/ps4/video_playback.md`) evaluates available OpenOrbis/homebrew paths and
records what is actually callable. Whichever backend is selected must satisfy
this contract:

1. **Hardware decode path** (preferred when confirmed available): implement
   `Ps4VideoDecodeHook` around the PS4 media/hardware decode API selected by
   `c09`; configure stream URI/codec, report geometry/fps/frameCount, support
   frame-accurate seek required by `VideoPlayer` (or buffer/reorder internally
   to satisfy `readFrame(index)` random access).
2. **Software decode path** (fallback if hardware decode is unavailable or
   codec unsupported): decode the original/transcoded stream with a
   permissively licensed software decoder (e.g. FFmpeg/libav if approved in
   `c09`) inside the hook. Prefer decoding into YUV and converting on GPU to
   RGBA8 (or extend the uploader contract to accept NV12/P010 if profiling shows
   CPU RGBA conversion is the bottleneck); keep the `VideoSource` contract
   RGBA8 unless a documented interface extension lands.
3. **Frame upload**: implement `VideoFrameUploader::upload(const
   VideoFrameView&, error)` on PS4 as a GCM/Vulkan texture update (coordinate
   with `d04` renderer backend and `c09`). Respect `stride`, call
   `onVideoClosed()` to release textures/buffers, and never block the audio
   thread. Upload failure returns false with a readable error; the player will
   retry on the next update.
4. **Audio clock**: the `d06` audio mixer / PS4 audio output backend supplies
   an `AudioClock` implementation advancing with rendered samples (48 kHz float
   or int16 mix per `d06`); on `onSeek(seconds)` it repositions audio playback.
   Keep `mediaTimeSeconds()` monotonic across loops by accumulating rendered
   samples across loop wraps.
5. **Threading/latency**: host player is single-threaded/deterministic. A PS4
   hook may decode asynchronously internally but `readFrame()` must return the
   requested frame or an error without violating memory bounds; queue depth is
   advisory via `Ps4DecoderConfig.decodeQueueDepth`.

## 5. Conversion pipeline expectations

Input inventory comes from original-game analysis tasks (never committed
here):

1. `a11`/`e04` locate in-game movies in the UE5 containers and record
   `analysis/video/video_inventory.json` / `extracted_manifest.json` (codec,
   resolution, fps, duration, audio tracks, byte sizes). Original files stay in
   `C:\dgps4-cache\analysis\video`, never in git.
2. Decide per-movie on PS4 delivery after `c09` confirms decoder support:
   - direct play of original/remuxed MP4 if container+codec supported;
   - transcode/remux (e.g. H.264/AAC MP4 or another `c09`-confirmed target) for
     unsupported codecs/profiles;
   - audio extracted/transcoded to the `d06` mixer's format and driven by the
     audio clock.
3. Runtime references go into the converted asset pack (`d03`/`d12` `.dgpack`
   manifest) as video stream entries plus audio track metadata; frame geometry
   and timing metadata must match `VideoInfo` (`width`, `height`, rational fps
   converted to double, `frameCount = round(duration * fps)`, duration =
   `frameCount / fps`). Note fp precision: 29.97/23.976 fps streams should be
   measured against `frameCount/fps`, not assumed integer seconds.
4. Offline pre-decoded RGBA sequences/DGFV are supported by the host runtime
   for tests, UI loops and tiny clips. They are **not** the default full-movie
   PS4 path because of bandwidth/memory:

| Resolution | RGBA8 frame bytes | 30 fps raw bandwidth | 60 s raw storage |
| --- | --- | --- | --- |
| 640x360 | 921,600 (~0.88 MiB) | ~27.6 MB/s | ~1.66 GB |
| 1280x720 | 3,686,400 (~3.52 MiB) | ~110.6 MB/s | ~6.64 GB |
| 1920x1080 | 8,294,400 (~7.91 MiB) | ~248.8 MB/s | ~14.93 GB |

   Those numbers exclude buffering/decoder overhead and are unsuitable for
   packaged movies on console storage/memory; use decoded YUV/hardware frames
   and GPU conversion on PS4. Use `ffprobe`/`ffmpeg` (or `tools/video/dgfv.py`
   for synthetic fixtures) when producing test sequences; do not commit
   extracted frames or `.dgfv` files derived from original media.

## 6. Build and tests

Standalone CMake build (C++17, no third-party dependencies):

```powershell
# Windows (PowerShell, MinGW/LLVM/MSVC)
pwsh scripts/build_video_host.ps1    # or: powershell -File scripts\build_video_host.ps1
```

```bash
# Linux / Git Bash / WSL
bash scripts/build_video_host.sh
```

Manual commands:

```powershell
cmake -S tests/video -B build/video-host -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build/video-host
ctest --test-dir build/video-host --output-on-failure
.\build\video-host\dg_video_tests.exe --timing-report reports\tasks\d11-timing-report.txt
```

The test executable (`tests/video/video_tests.cpp`, single binary, dependency
free) covers:

- type math/validation, frame pattern formatting, FNV-1a 64 vectors;
- `MemoryFrameUploader` (tight/stride repack, hash, validation, close/reset);
- directory auto-detect and manifest override, missing/wrong-size frames, gaps,
  malformed manifests, missing hints/paths;
- DGFV writer/open/read and 13 header/truncation/trailing-byte corruptions;
- infinite loop ticking at exact boundaries, multi-loop jumps with dropped
  frame accounting, finite loop N=2 ending/replay and loop allowance after seek;
- seek clamping/negative/NaN, pause no-advance, paused seek upload, seeking from
  Ended, 30 fps boundary epsilon (`t=0.1` selects frame 3);
- playback rate scaling and validation;
- audio-clock master timing, drift stats, stop/start fallback, unavailable clock,
  seek notify, positive drift, audio-driven end;
- audio stall timeout fallback and disabled stall guard;
- missing-decoder diagnostics and fake hardware hook adapter end-to-end
  (including invalid info and wrong frame size rejection);
- upload/decode failure retries without advancing time and uploader close hook;
- open option/source validation, reopen reset, factory errors;
- deterministic timing scenarios written to the timing report
  (`reports/tasks/d11-timing-report.txt`).

## 7. Limitations and follow-ups

- Real PS4 decode and GCM/Vulkan texture upload are not implemented in this
  host task; the default factory returns `nullptr` when no software decoder is
  compiled in and callers report the missing backend. Hook implementation
  depends on `c09` findings and `d04` renderer backend.
- Audio clock integration with the real mixer (`d06`) and asset pack references
  (`d03`/`d12`) are follow-ups; host `AudioClock`/`HostAudioClock` contract is
  ready.
- The player assumes a single playback thread. An asynchronous PS4 decoder hook
  must keep its own queue internally.
- YUV upload formats are not in `PixelFormat` yet; current contract requires
  RGBA8 output from sources. Add a documented extension if `c09` profiling
  selects direct NV12/P010 GPU upload.
- No original game video codec/container was decoded by this task; a11/e04/c09
  own that evidence.
