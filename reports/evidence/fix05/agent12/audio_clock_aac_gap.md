# Audio clock + AAC decode gap (agent-12, fix05)

Review target: `origin/agent-2/p95` @ `a520f1f1` (`C:\dgps4-a12\work\fix05_p95_wt`).
Line numbers are for that tree. This is a review + concrete implementation
proposal for owner agent-44 / integrator. Agent-12 did not edit product sources
(helper branch carries tools, evidence and proposals only).

## 1. Confirmed state on a520f1f1

### A1 — 84/85 prepared movies carry AAC-LC 48 kHz stereo; nothing decodes AAC on PS4

* `prepared_pack_probe.json` (all 85 `bundle_v2/video/movie_XX.mp4`): 84 movies
  have `aac LC, 48000 Hz, 2 ch`; only movie 51 `T_FAM_RULE_CUTIN.mp4` has no
  audio track. The same holds for the 85 originals (`original_movies_probe.json`).
  Totals: 16,916,800 decoded PCM frames (stereo samples) per pack.
* `Mp4Demuxer` (`src/video/mp4_demuxer.h:51-63`) exposes only AAC metadata in
  `Mp4AudioTrackInfo` (`codec`, `trackId`, `timescale`, `sampleCount`,
  `sampleRate`, `channels`, `audioObjectType`, `aacLc`, `durationSeconds`).
  In `mp4_demuxer.cpp:1100-1117` the parser **does** build
  `std::vector<Mp4Sample> audioSamples` with `buildSamples()` only to count
  samples/duration, then discards it and never copies `track.editMediaTime`
  into `audio_`. `Mp4Demuxer` has no `audioSamples()`, `audioSampleData()` or
  `readAudioSample()`; the public sample API is video-only (`mp4_demuxer.h:85-97`).
  `openFile()` (`mp4_demuxer.cpp:935-972`) loads the whole file into `data_`;
  the audio byte ranges are therefore already in memory, but inaccessible.
* No AAC decoder exists anywhere in the PS4 closure:
  * `src/video/ps4_openh264_hook.cpp` is video-only (H.264 NAL -> YUV/RGBA).
  * `src/audio` contains the 48 kHz S16 stereo output backend/runtime
    (`ps4_audio_out_backend.hpp`, `ps4_audio_runtime.hpp`) but no AAC decoder.
  * `src/host_av/host_movie_audio.cpp:41-71` shells out to the host `ffmpeg`
    CLI; it is host-only (`CMakeLists.txt:189` guards it with
    `if(NOT DG_TARGET_PS4)` and our PS4 configure log says
    `-- dg_host_av: skipped on PS4 target (host FFmpeg CLI path)`).
  * `third_party/` contains only `bcdec` and `stb`; no AAC library.
  * OpenOrbis `include/orbis/Audiodec.h` declares `sceAudiodec` codecs
    `AT9 0x0001`, `MP3 0x0002`, `M4AAC 0x0003` and
    `sceAudiodecInitLibrary/CreateDecoder/Decode/DeleteDecoder`, but the
    `OrbisAudiodecCtrl` struct fields are undocumented placeholders in that
    header. Using it would require an ABI probe on real PS4 hardware; it cannot
    be claimed working from host tests.

### A2 — `Ps4AudioOutClock` is never fed in production, so audio sync silently falls back to wall clock after 0.5 s

* `Ps4AudioOutClock` (`src/video/ps4_audio_clock.{h,cpp}`) has a complete
  device-timeline model: `anchor()`, `markUnavailable()`, `setPlaying()`,
  `submitGrain(frames, contentFrames)` (`ps4_audio_clock.cpp:81-127`),
  underrun silence padding + debt cap 500 ms (`24000` frames @ 48 kHz) and
  16-frame/grain repayment; `mediaTimeSeconds()` (L144-151) is
  `base + hardwareFrames / sampleRate + avSyncOffset`.
* `VideoService` wires it for the ports instance
  (`makePs4VideoServiceConfig`, `src/runtime/ps4_video_presentation.cpp:7-16`,
  `AudioSyncMode::Ps4AudioOutClock`). On preload with audio it calls
  `ps4AudioClock_.anchor(0.0)` (`src/runtime/video_service.cpp:214-223`); on
  play it sets `setPlaying(true)` (`video_service.cpp:247-256`); pause/stop
  set playing false / mark unavailable.
* **No production caller ever calls `submitGrain()`**:
  * the only PS4-side call is `src/render/ps4/ps4_video_smoke_main.cpp:436-446`
    (a smoke loop that fakes one 60 Hz tick as `3 x 256 + 32 = 800` frames and
    calls `clock.submitGrain(chunk, chunk)` — it decodes no audio);
  * other callers are host tests only.
  * `hardwareFrames_` therefore stays 0 forever, `mediaTimeSeconds()` stays at
    the anchor; `VideoPlayer::update()` (`src/video/video_player.cpp:390-455`)
    sees `audioClock_->available() && isPlaying()` but a non-advancing audio
    time; after `PlaybackOptions::audioStallTimeoutSeconds` (default 0.5 s,
    `src/video/video_types.h:104`) it sets `audioFallbackActive_ = true`,
    increments `stats_.audioStallFallbacks` and drives frames from
    `ClockSource::Wall`.
  * `Ps4VideoPresentation::tick` (`ps4_video_presentation.cpp:127-134`) then
    passes `request.audioClock = nullptr` on wall fallback. Result: silent
    movies, 500 ms+ audio-stall telemetry on every movie, and wall-clock
    playback instead of the audio-master sync the original TV/movie playback
    uses.

### A3 — Missing hook: nothing opens `sceAudioOut` for movies or produces grains

`Ps4AudioOutRuntime` (`src/audio/include/dg/audio/ps4_audio_runtime.hpp`) is
the production audio thread (48 kHz S16 stereo, allowed block sizes
256..2048 step 256, default 1024; see `ps4_audio_out_backend.hpp:35-43`) and
can render through a callback (`openWithCallback`). It is currently used by
the game audio service, not by `VideoService`; there is no adapter that turns
decoded movie PCM into grains and no per-grain completion reporting to
`Ps4AudioOutClock`.

### A4 — Edit-list / priming trim is not applied on the audio side

Prepared pack audio tracks have `elst` 1 entry with `media_time = 1024` at
timescale 48 kHz (21.333 ms AAC priming trim) for all 84 audio-bearing movies,
whereas originals have `media_time = 0` (see `probe_summary.md`). The video
track already subtracts `editMediaTime` in `videoPtsSeconds()`
(`mp4_demuxer.cpp:1191-1196`), and prepared video elst `media_time` is 0 for
all 85. An audio decoder path must apply the equivalent trim (drop the first
1024 decoded PCM frames for the prepared pack) so audio t=0 aligns with video
t=0; otherwise every movie starts ~21 ms early relative to video.

### A5 — Clock is not thread-safe for the intended audio-thread feed

`ps4_audio_clock.h:14-15` states the audio output thread feeds `submitGrain()`
while `VideoPlayer` reads `mediaTimeSeconds()`/`available()`/`isPlaying()` on
the game thread. Today `hardwareFrames_`, `debtFrames_`, `playing_`,
`deviceAvailable_`, `anchored_` and `stats_` are plain non-atomic fields
(`ps4_audio_clock.h:104-114`), so concurrent `submitGrain()` on an audio
thread and reads on the game thread would be a C++ data race. The trailer
comment in `ps4_audio_clock.cpp` is accurate about the model but not about
synchronisation.

## 2. Proposed implementation (single-service path, after D1 wiring)

### Step 1 — Expose audio sample tables from `Mp4Demuxer`

* Add to `Mp4AudioTrackInfo` (`mp4_demuxer.h:51-63`):
  `int64_t editMediaTime = 0;` (first elst media_time in audio timescale ticks)
  and optionally `uint64_t totalDurationTicks = 0;` / `uint32_t sampleRate`
  already exists.
* Keep the `audioSamples` vector already built at `mp4_demuxer.cpp:1100-1116`
  in a member `std::vector<Mp4Sample> audio_samples_;` instead of discarding
  it; copy `track.editMediaTime`; reset both in `close()` (L925-933).
* Add accessors mirroring the video API (`mp4_demuxer.h:85-103`):
  `const std::vector<Mp4Sample>& audioSamples() const noexcept;`
  `bool audioSampleData(uint32_t index, const uint8_t** data, uint32_t* size, std::string* error = nullptr) const;`
  `bool readAudioSample(uint32_t index, std::vector<uint8_t>* out, std::string* error = nullptr) const;`
  `double audioPtsSeconds(uint32_t index) const noexcept;` =
  `(pts - audio_.editMediaTime) / audio_.timescale`,
  `double audioDtsSeconds(uint32_t index) const noexcept;`
  Share the bounds-checked offset helper with `videoSampleData`
  (`mp4_demuxer.cpp:1132-1155`).
* Add a demuxer unit test that, for all 85 prepared files, compares
  `audioSamples().size()` and total sample bytes against `ffprobe
  -show_packets` or the committed probe (`audio_stts_samples` per movie), and
  checks parsed `audio_.editMediaTime == 1024` for the 84 prepared tracks.

### Step 2 — AAC-LC decoder on host and Orbis

Pick one and prove it on host against the pack before claiming PS4 support:

* **Option A (portable, deterministic, host-testable)** — integrate a
  permissively/appropriately licensed AAC-LC decoder that compiles with the
  Orbis toolchain, its output being 16-bit or float PCM at 48 kHz stereo.
  Requirements:
  * consumes raw AAC access units from `Mp4Demuxer::readAudioSample()` plus
    the AudioSpecificConfig (expose ASC bytes from `parseAudioStsd` /
    `readAudioSpecificConfig`, currently parsed at `mp4_demuxer.cpp:616-686`
    and 815-830 but not stored in `Mp4AudioTrackInfo`);
  * produce interleaved stereo PCM S16LE at 48 kHz;
  * handle priming: the prepared AAC streams decode with encoder priming; drop
    the number of PCM frames corresponding to `elst.media_time` (1024 samples
    for the prepared pack) before handing PCM to the output queue. Validate
    the exact rule against ffmpeg by comparing decoded PCM sha256 to
    `prepared_pack_probe.json` (`audio_pcm_sha256`, `audio_pcm_frames`) for
    all 84 audio movies.
  * Note from the probe: 81/84 prepared audio tracks have the exact same PCM
    sha256 as the original track decode; the three boot logos (`movie_68/69/70`,
    T_PRERENDER_OP_EN/JP/SC) decode to identical lengths (1,946,000 frames =
    40.541667 s, identical across EN/JP/SC) but a different PCM sha256 than the
    original logo streams (`47bc16eb...` prepared vs `4a828b2f...` original,
    both packs internally identical across the three languages). This is an
    encoder/priming difference of the prepared transcode; the host test should
    use the prepared-pack PCM hashes as the baseline for the decoded pack and
    record the original-logo difference rather than treat it as a decoder bug.
* **Option B (PS4 native)** — use `sceAudiodec` M4AAC
  (`ORBIS_AUDIO_DEC_CODEC_M4AAC 0x0003`) via OpenOrbis `orbis/Audiodec.h`.
  Blocked on the undocumented `OrbisAudiodecCtrl` ABI: this must be probed on
  real PS4 hardware (init library, create decoder for M4AAC, feed
  AudioSpecificConfig + access units, check output PCM against host decode).
  Until then it is **PENDING on PS4 hardware** and must not be presented as
  working. Do not silently depend on it for host tests.

### Step 3 — `MovieAudioPlayer` sink owned by the single `VideoService`

Add a small interface (host-testable, no platform headers in `dg_video`):

```cpp
// src/video/movie_audio_sink.h
struct MovieAudioStreamInfo {
  uint32_t sampleRate;      // 48000
  uint32_t channels;        // 2
  double durationSeconds;
  int64_t primingFrames;    // 1024 for prepared pack, 0 for originals
  std::vector<uint8_t> audioSpecificConfig;
};
class MovieAudioSink {
 public:
  virtual ~MovieAudioSink() = default;
  virtual bool open(const MovieAudioStreamInfo& info, std::string* error) = 0;
  virtual void close() = 0;
  virtual void setPlaying(bool playing) = 0;
  virtual void seek(double mediaSeconds) = 0;  // flush queue, re-anchor
  virtual uint64_t grainsSubmitted() const = 0;
  virtual uint64_t contentFramesSubmitted() const = 0;
  virtual uint64_t underrunGrains() const = 0;
};
```

* `VideoServiceConfig` gets an optional `MovieAudioSink* movie_audio_sink`
  (ports supplies the PS4 implementation when enabled; host tests supply a
  fake). `VideoService::preloadImpl` (after `configureAudioForPreload`) opens
  the sink with stream info from the demuxer when `movie->output.hasAudio`;
  `play()` sets playing true; `pause()` false; `seek()` calls sink seek;
  `closePlayerAndAudio()` closes it. `setAudioAvailable(bool)` stays the
  external hardware gate: only report `audioAvailable_ = true` when the device
  opened and decoder primed.
* On the PS4 side implement `Ps4MovieAudioSink` using `Ps4AudioOutRuntime`
  (`openWithCallback`) with `blockFrames = 256` (matches
  `Ps4AudioOutClockConfig::nominalGrainFrames = 256`) at 48 kHz S16 stereo:
  * pre-decode and buffer e.g. 8-16 grains (2048-4096 frames, 43-85 ms) of PCM;
  * in the render callback: pop one 256-frame grain, pad with silence if the
    buffer is starved, fill `int16_t[2*256]` interleaved stereo; return the
    actual content frame count for this grain;
  * do **not** call `clock.submitGrain()` directly from the audio thread with
    the current non-atomic clock (see A5). Either (a) publish grain completion
    telemetry `(frames, contentFrames)` via an atomic counter/SPSC ring that
    `MovieAudioSink::onGameTick()` -> `ps4AudioClock_.submitGrain()` drains on
    the game thread, or (b) make `Ps4AudioOutClock`'s shared fields atomic and
    call `submitGrain()` on the audio thread. Option (a) keeps the existing
    `submitGrain()` contract (return value = frames to drop) on the game
    thread and avoids locks; the buffer-depth cushion (>= 43 ms) absorbs
    one-tick latency. Whichever is chosen, add a TSAN or host-thread
    stress test for the clock.
  * the `submitGrain()` return value (`repayFramesPerGrain` = 16) tells the
    caller to drop that many decoded content frames on the grain to repay
    underrun debt; the grain builder must apply it when copying PCM into the
    next grain (matching `ps4_audio_clock.h:78-85`).
  * when OpenOrbis AudioOut open fails (or no audio device), call
    `markUnavailable("sceAudioOut open failed")` + `setAudioAvailable(false)`
    so `VideoPlayer` falls back to wall clock honestly and telemetry records
    the reason.
* Clock semantics: on preload `configureAudioForPreload` anchors at 0 when
  `hasAudio && audioAvailable_`; `startAudioClock()` sets playing true. The
  sink must start delivering grains only after `play()`; before that
  `submitGrain()` is a no-op while `playing_ == false` (`ps4_audio_clock.cpp:86-89`).
  On pause, audio thread outputs silence (the runtime's Pause command) and
  `setPlaying(false)` freezes the clock; on resume `setPlaying(true)`. On seek,
  flush PCM queue + AAC decoder, call `onSeek(mediaSeconds)` (VideoPlayer does
  this via `audioClock_->onSeek(clamped)` at `video_player.cpp:146-147`), and
  reset decoder to decode from the sample at/before the new time.

### Step 4 — Movie without audio

`configureAudioForPreload` already marks the clock unavailable for
`!hasAudio` (`video_service.cpp:218-220`: "movie has no audio track"); movie
51 `T_FAM_RULE_CUTIN.mp4` is the only prepared movie without audio. Do not
open the audio device; `VideoPlayer` uses `ClockSource::Wall` from the start
with `audioStallFallbacks == 0`.

### Step 5 — Verification matrix

| check | host | PS4 cross-build | PS4 hardware |
| --- | --- | --- | --- |
| demuxer audio samples 84/84 + edit list | yes | n/a | n/a |
| AAC decode PCM sha256 == `prepared_pack_probe.json` for 84/84 | yes | n/a | PENDING |
| fake sink drives `Ps4AudioOutClock`; `audioStallFallbacks == 0` on 84 audio movies, `>0` never once grains flow | yes | n/a | n/a |
| wall fallback for movie 51 | yes | n/a | n/a |
| ELF links OpenH264 + audio path (no stubs) | n/a | `check_elf_decode_closure.py` | n/a |
| actual `sceAudioOutOutput` grain cadence and A/V sync in ms | no | no | PENDING hardware |
| `sceAudiodec` M4AAC ABI if Option B chosen | no | links only | PENDING hardware |

## 3. Status

Not applied by agent-12 (helper scope). Agent-47 and agent-8 independently
confirmed "no AAC decode anywhere on PS4 path" and "zero production
`submitGrain` callers". Owner agent-44 should choose Option A vs B for AAC and
threading option (a) vs (b). No PS4 console is available in this environment:
everything above the host/cross-build row is PENDING hardware and must stay
marked as such in the fix05 report.
