# PS4 audio backend interface and design (d06 handoff to c10)

## Status

- **Confirmed (host-built and tested):** the `AudioBackend` contract in
  `src/audio/include/dg/audio/audio_backend.hpp`, the 48 kHz stereo mixer, shared
  float->S16 conversion (`convertFloatToPcm16`), and a complete `AudioBackend`
  implementation (`WavFileBackend`) exercised by 11 host tests / 147,751 checks.
- **Design only (not compiled or run on PS4):** the `Ps4AudioOutBackend` mapping
  below. No OpenOrbis/ps4-kit headers or PS4 hardware were available in this
  workspace, so SDK symbol names, constants, return codes and granularity limits
  are marked **verify** and must be checked against the installed headers selected
  by `c03`/`c10` and the console test plan (`c12`).

## 1. Backend contract (`dg::audio::AudioBackend`)

```cpp
using AudioRenderCallback = void (*)(void* user, float* interleavedStereo, size_t frames);

class AudioBackend {
public:
  virtual ~AudioBackend() = default;
  virtual AudioBackendInfo info() const = 0;
  virtual bool open(const AudioSpec& spec, AudioRenderCallback callback, void* user,
                    std::string* error = nullptr) = 0;
  virtual bool start() = 0;
  virtual void stop() = 0;
  virtual void close() = 0;
  virtual bool isRunning() const = 0;
  virtual AudioBackendStatus status() const = 0;
};
```

Key properties (all host-tested through `WavFileBackend`):

| Property | Contract |
| --- | --- |
| `AudioSpec` | Mix rate 48,000 Hz, 2 channels (stereo interleaved). PS4 backend rejects anything else. |
| Callback buffer | Interleaved stereo float (`2 * frames` floats), overwritten every call, nominally `[-1, 1]`. |
| `AudioBackendInfo` | `name`, `kind` (`RealtimeDevice`/`OfflineFile`), `spec`, `preferredBlockFrames`, `outputFormat`, `realtime`. |
| Lifecycle | `open()` validates/binds only; `start()` begins output; `stop()` stops and finalizes; `close()` releases resources (idempotent). |
| `AudioBackendStatus` | `open`, `running`, `callbacks`, `framesRendered`, `framesOutput`, `underruns`, `errors`. |
| Format conversion | Backends that output S16 must use `convertFloatToPcm16()` (`lround(clamp(x,-1,1)*32767)`), matching `Mixer::renderInt16()`. |
| Threading | Control calls on one control thread; audio-thread callback must be real-time safe (no allocation, locks, or I/O). |

`WavFileBackend` drives the callback synchronously via `renderOffline(frames)` and
writes either PCM16 or float32 WAV. Run the same `Mixer` + `renderCallback`
through `WavFileBackend` on host to capture golden output for parity tests.

## 2. PS4 AudioOut target configuration

- Output: **48,000 Hz, stereo, signed 16-bit PCM interleaved** (the console's
  standard main output format).
- Grain: **256 frames** (`kDefaultBlockFrames`) = 5.333 ms; 256 frames x 2 channels
  x 2 bytes = **1,024 bytes per grain**.
- Buffering: submit two grains ahead (double buffering, ~10.7 ms queued) or three
  if the SDK/port latency budget requires it; keep one scratch float buffer
  (`256 * 2 * sizeof(float) = 2 KiB`) and one S16 grain buffer (1 KiB).
- The mixer itself is format-agnostic; the PS4 backend calls
  `callback_(user_, floatGrain, 256)` then `convertFloatToPcm16(floatGrain,
  s16Grain, 512)` before output. This is the exact path already verified against
  `Mixer::renderInt16()` on host.

## 3. PS4 backend mapping (`Ps4AudioOutBackend`)

Public homebrew SDKs expose an AudioOut API along these lines (names/headers are
**verify against the installed OpenOrbis or ps4-kit headers** before coding):

| Backend step | Expected PS4 call (verify) | Notes |
| --- | --- | --- |
| `open(spec, cb, user)` | `sceAudioOutOpen(portType, portNo, grainFrames, 48000)` | Expected header `<orbis/audioout.h>` (verify include path). `portType` likely `SCE_AUDIO_OUT_PORT_TYPE_MAIN` (verify available port types/constants); `portNo = 0`; `grainFrames = 256` (verify allowed granularity). Returns handle or negative error code. |
| grain format | S16 stereo interleaved, 256 frames/channel | Convert with `convertFloatToPcm16()`. |
| `start()` | spawn audio thread | Thread loop renders one grain, converts to S16, calls `sceAudioOutOutput(handle, s16Grain)`. |
| pacing | `sceAudioOutOutput` blocks when the port queue is full | Blocking call provides natural 48 kHz clock; verify blocking semantics and return value. |
| `stop()` | clear stop flag, join audio thread, drain | Expected `sceAudioOutOutput(handle, nullptr)` drains pending audio (verify); then join. |
| `close()` | `sceAudioOutClose(handle)` | Idempotent wrapper; also `sceAudioOutSetVolume(handle, ...)` if per-port volume is used (verify flag/mask encoding). |
| error handling | negative return values | Increment `status_.errors`, record last code, stop output thread. |

### Audio-thread loop (design sketch, not compiled)

```cpp
// Owned by Ps4AudioOutBackend. Single producer (control) / single consumer (audio).
void Ps4AudioOutBackend::audioThreadMain() {
  while (!stopRequested_.load(std::memory_order_acquire)) {
    callback_(user_, floatGrain_.data(), grainFrames_);        // Mixer::renderFloat
    convertFloatToPcm16(floatGrain_.data(), s16Grain_.data(), grainFrames_ * 2);
    const int rc = sceAudioOutOutput(handle_, s16Grain_.data()); // verify symbol/signature
    if (rc < 0) {
      recordError(rc);                                          // atomic lastError_
      break;
    }
    statusFramesOutput_.fetch_add(grainFrames_, std::memory_order_relaxed);
    statusCallbacks_.fetch_add(1, std::memory_order_relaxed);
  }
}
```

Double-buffer note: if `sceAudioOutOutput` does not copy the buffer before
returning, alternate between two S16 grain buffers per in-flight slot (the call is
expected to consume/copy the buffer before blocking returns; verify in SDK docs).

### Class outline (design only)

```cpp
struct Ps4AudioOutConfig {
  int portType = 0;              // verify: SCE_AUDIO_OUT_PORT_TYPE_MAIN
  int portNo = 0;
  uint32_t sampleRate = 48000;   // must be 48000
  uint16_t channels = 2;         // must be stereo
  size_t grainFrames = 256;      // verify allowed granularity
};

class Ps4AudioOutBackend final : public AudioBackend {
  // info(): {"ps4-audioout", BackendKind::RealtimeDevice, {48000,2}, 256, Int16, true}
  // open(): validates 48000/2/grain, opens AudioOut handle, allocates scratch
  // start(): launches audio thread (preallocated, no allocation in loop)
  // stop(): signals stop, drains, joins; finalizes counters
  // close(): closes handle, frees resources; idempotent
  // status(): snapshot of atomics (open/running/callbacks/frames/underruns/errors)
};
```

## 4. Threading and real-time rules

- `Mixer` is **single-threaded**. Only the PS4 audio thread may call
  `Mixer::renderFloat()` and voice/bus mutation helpers.
- Control-thread requests (play BGM, stop voice, change bus gain, stream refill)
  must be posted through a bounded SPSC command ring or applied between grains;
  never mutate the mixer concurrently with rendering.
- Preallocate per-voice streaming FIFOs and scratch buffers before `start()`.
  Current `Mixer` uses `std::vector` scratch (`busScratch_.assign` does not allocate
  once capacity is reached, but streaming `fifo.erase/insert` can allocate on growth);
  reserve capacities at voice creation (already `reserve(kStreamChunkFrames*4*ch)`)
  and harden in `c10` with a no-allocation test harness.
- Audio thread must not log, lock a heap mutex, open files, or call into asset I/O.
  Streaming decode/refill happens on a worker thread feeding `AudioStream`, or the
  stream is preloaded; document whichever `c10` selects.

## 5. Bus mapping for the game

From the project context, cooked audio content is organized under
`/Game/Bacchus/...` packages `SC_BGM`, `SC_SE`, `SC_Voice`, `SC_Master`.
Mapping to `dg::audio::BusId`:

| Game package | Mixer bus | Typical content |
| --- | --- | --- |
| `SC_BGM` | `BusId::BGM` | looping music |
| `SC_SE` | `BusId::SFX` | sound effects / one-shots |
| `SC_Voice` | `BusId::Voice` | voice lines / streaming |
| `SC_Master` | `BusId::Master` | global gain/mute stage |
| (UI widgets) | `BusId::UI` | menu/click sounds |

All buses route into `Master`, whose gain is applied exactly once at the output.

## 6. Latency and buffering budget

| Quantity | Value |
| --- | --- |
| Sample rate / channels | 48,000 Hz / 2 |
| Grain | 256 frames = 5.333 ms |
| Queued grains (double buffer) | 2 = 10.667 ms |
| Per-grain bytes | 1,024 B (S16 stereo) |
| Mixer callback work per grain | 256 frames x active voices (linear, no allocation in steady state) |

If audio glitches occur on console, verify allowed granularity/port type and try
512-frame grains or triple buffering; record the result in the `c10` report.

## 7. Verification plan for c10 / c12

1. Verify OpenOrbis/ps4-kit header path, function names, port-type and granularity
   constants against the installed SDK; update the mapping table.
2. Implement `Ps4AudioOutBackend` in `src/audio/src/ps4_audio_backend.cpp` behind a
   CMake option (e.g. `DG_AUDIO_ENABLE_PS4`), linking only the PS4 SDK audio library.
3. Host parity test: run the same `Mixer` + reference mix through the PS4
   conversion path (`renderFloat` -> `convertFloatToPcm16`) and `WavFileBackend`
   PCM16; byte equality is already guaranteed by `renderInt16` equivalence tests.
4. On console: open/start/stop/close lifecycle, 48 kHz S16 audible output, bus
   gain/mute, one-shot vs looping streaming voices, clean stop/drain/restart.
5. Instrument `underruns`/`errors` and last error code; test long run (>= 10 min)
   for dropped grains and memory stability.
6. Confirm behavior when the port is busy or another app owns audio; report error
   path to the user (fallback / retry) rather than hanging.

## 8. Open questions (must be answered with SDK evidence in c10)

- Exact header (`orbis/audioout.h` or equivalent) and symbol spellings/signatures.
- Allowed grain sizes and whether 48 kHz is the only/main rate.
- Whether PS4 AudioOut accepts float32 directly (design assumes S16 only).
- Exact return codes for busy/invalid port/parameter errors and drain semantics of
  a null output pointer.
- Whether `sceAudioOutOutput` copies the caller buffer synchronously (affects
  single vs double grain scratch buffers).
