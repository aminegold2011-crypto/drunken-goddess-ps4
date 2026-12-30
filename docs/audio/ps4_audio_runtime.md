# PS4 audio runtime — thread, command queue, clock pump and mixer integration (task s11)

## Overview and status

`dg::audio::Ps4AudioRuntime` (`src/audio/include/dg/audio/ps4_audio_runtime.hpp`,
`src/audio/ps4_audio_out_backend/ps4_audio_runtime.cpp`) is the production wrapper
around the s02 `Ps4AudioOutBackend`. It adds:

- a **dedicated audio thread** that blocks in `sceAudioOutOutput(handle, block)`
  and drains once with `sceAudioOutOutput(handle, nullptr)` on stop;
- a **lock-free SPSC command ring** (256 entries) drained at the start of every
  audio block so `d06` `Mixer`, `g05` `CueController` and output controls are only
  mutated on the audio thread;
- **format negotiation** against the only OpenOrbis AudioOut format
  (48000 Hz, S16 stereo, MAIN port);
- **volume/mute** handling: software output gain/mute plus hardware port volume;
- **telemetry**: command queue health, rendered/submitted/paused blocks, device
  errors, drain info and host-mock underrun/overrun counters;
- **clock output for A/V sync**: a seqlock snapshot (`Ps4AudioClockState`) and an
  optional audio-thread observer hook (`Ps4AudioClockObserver`).

Confirmed in this workspace (Windows host, **not executed on PS4 hardware**):

- Host mock tests — `dg_ps4_audio_runtime_tests`, 10 suites / 5,730 checks, 0
  failures on MinGW g++ 14.2.0, Clang 20.1.8 and MSVC 19.44.35230; `ctest` 4/4
  targets pass on all three toolchains; final binaries re-ran 50× each with 0
  failures. Existing s02 suite unchanged: 10 tests / 26,867 checks.
- PS4 cross-compile — CMake `CMAKE_SYSTEM_NAME=Orbis` static build of `dg_audio`
  (10 objects including `ps4_audio_runtime.cpp.obj`, no fake/tests) compiles
  cleanly with OpenOrbis v0.5.4 headers; manual `ld.lld` link of a runtime smoke
  `main` produced a PIE ELF (2,010,472 bytes) importing exactly the six `sce*`
  symbols (`sceAudioOutInit/Open/Output/SetVolume/Close`,
  `sceUserServiceInitialize`) with `NEEDED libkernel.so`,
  `libSceAudioOut.so`, `libSceUserService.so`.

Hardware behavior (blocking cadence, drain, underrun visibility, volume
concurrency, suspend/resume) is **unverified**; see
[Console verification steps](#console-verification-steps) and
[Pending hardware checks](#pending-hardware-checks).

## Files

| Path | Purpose |
| --- | --- |
| `src/audio/include/dg/audio/ps4_audio_runtime.hpp` | Public API: negotiation, command ring/commands, runtime config, telemetry, clock state, observer, `Ps4AudioRuntime` |
| `src/audio/ps4_audio_out_backend/ps4_audio_runtime.cpp` | Implementation of negotiation, SPSC ring, runtime lifecycle/render/commands/clock/telemetry |
| `src/audio/include/dg/audio/ps4_audio_out_backend.hpp` | s02 backend extended with `useAudioThread`, `blockingOutput`, atomic `framesSubmitted()`, thread-safe blocking `FakePs4AudioOutDevice` |
| `src/audio/ps4_audio_out_backend/ps4_audio_out.cpp` | Backend shared thread loop (`audioThreadMain`), start/stop/join/drain, suppressed error on stop-aborted block |
| `src/audio/ps4_audio_out_backend/ps4_audio_out_fake.cpp` | Thread-safe host mock with blocking output mode, abort wake-up and test wait helpers |
| `src/audio/include/dg/audio/cue_controller.hpp`, `src/audio/src/cue_controller.cpp` | Added `setBusMuted(BusId,bool)` / `busMuted(BusId)` for runtime bus-mute commands |
| `src/audio/tests/test_ps4_audio_runtime.cpp` | Host mock test suite (`dg_ps4_audio_runtime_tests`, host-only) |
| `src/audio/CMakeLists.txt` | Adds runtime source; host-only test target/CTest; `POSITION_INDEPENDENT_CODE ON` for the PS4 `dg_audio` target |

## Public API

### Format negotiation

```cpp
enum class Ps4AudioSpecMatch : uint8_t { Exact, ConversionRequired, Unsupported };
Ps4AudioNegotiationResult negotiatePs4AudioOutput(const AudioSpec& requested);
```

- `Exact` (accepted): `48000 Hz`, 2 channels. The runtime only opens on `Exact`.
- `ConversionRequired` (rejected with reason): valid 48 kHz mono (upmix needed)
  or 24/32/44.1/96 kHz stereo/mono (resample to 48 kHz needed); flags
  `needsRateConversion` / `needsChannelConversion`; `device` is always
  `{48000, 2}`. The runtime does not resample; the mixer/caller must produce
  48 kHz stereo float PCM.
- `Unsupported` (rejected): zero sample rate/channels or more than 2 channels.

### Lock-free command ring

```cpp
enum class Ps4AudioCommandType : uint8_t {
  None, SetBusGain, SetBusMuted, StopAllVoices, Pause, Resume, Seek
};
struct Ps4AudioCommand {          // trivially copyable POD, 24 bytes
  Ps4AudioCommandType type; BusId bus; float value; double seconds;
};
class Ps4AudioCommandRing {       // capacity 256 (power of two)
  bool push(const Ps4AudioCommand&) noexcept;   // producer only
  bool pop(Ps4AudioCommand&) noexcept;          // consumer only
  size_t size() const noexcept; bool empty() const noexcept;
  bool full() const noexcept; void clear() noexcept; // clear only when quiescent
};
```

`head_`/`tail_` are `std::atomic<uint32_t>` with relaxed/acquire-release ordering;
no allocation, locks or blocking. Factories: `makeBusGainCommand`,
`makeBusMutedCommand`, `makeStopAllVoicesCommand`, `makePauseCommand`,
`makeResumeCommand`, `makeSeekCommand`. It is a **single-producer** ring: one game
thread enqueues; the audio thread pops at block start. `clear()` is only called
by `openInternal()`/`close()` on the control thread while the backend thread is
not running.

Command execution (`executeCommand`):

| Command | `openWithMixer` | `openWithController` | `openWithCallback` |
| --- | --- | --- | --- |
| `SetBusGain` | `Mixer::setBusVolume(bus, value)` | `CueController::setBusGain(bus, value)` | ignored (owner handles buses) |
| `SetBusMuted` | `Mixer::setBusMuted(bus, value != 0)` | `CueController::setBusMuted(bus, value != 0)` | ignored |
| `StopAllVoices` | `Mixer::stopAllVoices()` | `stopAllBgm(0)` + `stopAllSe()` + `stopAllVoices()` | ignored |
| `Pause` | sets `paused=true`, increments `pauses` | same | same |
| `Resume` | sets `paused=false`, increments `resumes` | same | same |
| `Seek` | re-anchors clock base seconds, increments `seeks` | same | same |

`enqueueCommand()` returns `false` and increments `commandsDropped` when the
runtime is closed, the command type is invalid (`None`/out of range), a `Seek`
carries a non-finite time, or the ring is full. Accepted commands increment
`commandsEnqueued` and update the high-water mark `commandMaxDepth`. Commands
are applied in FIFO order at the next block start; `commandsApplied` counts
popped commands (including ignored bus/stop commands under callback mode).

### Runtime configuration and lifecycle

```cpp
struct Ps4AudioRuntimeConfig {
  Ps4AudioOutConfig backend{};       // blockFrames default 1024 (256..2048 step 256)
  bool hostBlockingOutput = true;    // host only; false exercises BUSY/overrun path
  float outputGain = 1.0f;           // initial software gain, finite, 0..4
  bool startMuted = false;
  bool startPaused = false;
};
```

`openWithMixer(spec, Mixer*, error*)`, `openWithController(spec, CueController*,
error*)`, `openWithCallback(spec, AudioRenderCallback, void* user, error*)`:

- reject if already open, if `config.outputGain` is non-finite/outside `[0,4]`,
  or if `negotiatePs4AudioOutput(spec)` is not `Exact`;
- require a non-null source; Mixer/Controller must report `sampleRate() == 48000`;
- reset per-session command/telemetry/clock/gain/mute/pause state, then call
  `Ps4AudioOutBackend::open({48000,2}, renderTrampoline, this)`;
- `start()` returns `false` when not open or when the backend rejects start;
  `stop()` joins the audio thread and drains once; `close()` stops and closes the
  port; the destructor calls `close()`. A runtime may be re-opened after
  `close()`.
- `backend()` exposes the underlying `Ps4AudioOutBackend` for low-level status.

### Volume and mute

- **Software output (audio thread):** `setOutputGain(float)` rejects non-finite
  values and clamps to `[0, 4]` (`kMaxGain`); `setMuted(bool)` is an atomic
  flag. Both are read at the start of every block and apply after the source has
  rendered. Mute or gain 0 writes exact zeros while the source keeps rendering
  and the clock keeps advancing (unlike pause). Non-unit gain multiplies each
  sample and clamps with `clampSample`. Both are safe from any thread while open.
- **Hardware port volume:** `setVolume(left, right, error)` delegates to
  `Ps4AudioOutBackend::setVolume` (`sceAudioOutSetVolume`, 0..32768 = 0 dB,
  flags stereo). Control thread only while open; validated to `0..32768`.
  `backend_.volumeLeft()/volumeRight()` are surfaced in telemetry.

### Lifecycle and render path

`renderTrampoline` is invoked by the backend on its audio thread per block:
drain commands → if paused, fill silence and increment `pausedBlocks` (no source
call, no observer, no `framesRendered`/`callbacks`) → otherwise call the source
(`Mixer::renderFloat`, `CueController::renderFloat`, or the callback) → apply
software gain/mute → increment `callbacks_`/`framesRendered_` → invoke the clock
observer → backend converts float to S16 and calls `platformOutput()`. Pause
therefore still feeds the device with silence blocks so playback and the backend
loop stay alive, while the media clock and source are frozen. An exception from
the callback (if any) is caught at the trampoline and produces silence.

## Threading and lifetime rules

- **Audio thread:** on PS4 the backend always spawns `std::thread` in `start()`
  running `Ps4AudioOutBackend::audioThreadMain()`:
  `renderAndSubmitBlock()` loops until `stopRequested_`; each iteration runs the
  render callback, converts to S16, and blocks in `sceAudioOutOutput(handle,
  s16)`. `stop()` sets `stopRequested_`, joins the thread, then issues one
  `platformDrain()` (`sceAudioOutOutput(handle, nullptr)`) after the join so no
  other call is in flight on the handle. `close()` calls `stop()` then
  `sceAudioOutClose(handle)`. A negative `sceAudioOutOutput` during normal
  operation increments `deviceErrors`, stores `lastDeviceError` and exits the
  loop (`running=false`); a negative return observed after `stop()` was
  requested is treated as cancelled shutdown and not counted.
- **Host runtime mode:** `Ps4AudioRuntime` forces `backend.useAudioThread=true`
  and `blockingOutput=config.hostBlockingOutput`. The same `audioThreadMain()`
  loop runs against `FakePs4AudioOutDevice`: in blocking mode `output()` waits
  on a condition variable while the device ring is full (default 4 blocks),
  waking on `consumeFrames()` or on `stop()`'s `abortBlockingWait()`. `stop()`
  then joins and calls `platformDrain()` (the mock clears queued frames and
  counts `drainCalls_`/`drainedFrames_`). With `hostBlockingOutput=false`,
  `output()` returns `kPs4AudioOutErrorBusy` on a full ring and counts
  `overrunEvents`/`overrunFrames`; the backend then counts `deviceErrors` and
  exits the thread. The s02 default (`useAudioThread=false`) remains unchanged:
  direct `Ps4AudioOutBackend::start()` on host keeps deterministic `pumpBlock()`
  pumping for the existing 26,867-check s02 suite.
- **Control thread calls:** `open*`, `start`, `stop`, `close`, `setVolume`,
  `setClockObserver` are control-thread calls; only one thread may call them at
  a time and they must not be called from the render callback/audio thread.
- **Any-thread calls while open:** `enqueueCommand`, `seek`, `setPaused`,
  `setOutputGain`, `setMuted`, `telemetry`, `clockState`, `mediaTimeSeconds`,
  `backend().framesSubmitted()` are atomic-only and safe from the game thread.
  `enqueueCommand` must have a single producer thread.
- **Source ownership:** the `Mixer`, `CueController` or callback `user` pointer
  must remain alive from `open*()` until after `close()` returns. The runtime
  touches the source only on the audio thread. All `Mixer`/`CueController`
  mutations while running must go through commands; do not call their APIs
  directly from the game thread (they are not thread-safe).
- **Observer ownership:** `setClockObserver(observer, user)` should be called
  before `start()` (or while stopped); `user` must outlive the running backend.
- **Real-time safety:** per block the runtime performs no heap allocation, no
  locks, no I/O and no logging. `drainCommands()`/`executeCommand()` are
  allocation-free. The backend allocates its float/S16 block buffers at `open()`
  and keeps two S16 buffers to avoid reuse hazards while a device call is in
  flight.
- **Restart:** `stop()` resets `drained_`/`stopRequested_`; `start()` reaps any
  stale joinable thread left by a device error before spawning a new one.

## Telemetry

`Ps4AudioTelemetry telemetry() const` is a lock-free-ish snapshot (individual
atomics; not a cross-field transaction):

- Identity/state: `open`, `running`, `paused`, `muted`, `clockPlaying`
  (`running && !paused`), `sampleRate` (48000), `channels` (2), `blockFrames`,
  `deviceHandle`, `lastDeviceError`, `hardwareVolumeLeft/Right`, `outputGain`.
- Render/output: `callbacks` (= `blocksRendered`, non-paused render callbacks),
  `pausedBlocks` (silence blocks emitted while paused), `framesRendered` (media
  frames rendered while playing), `framesSubmitted` (frames accepted by the
  device, from backend atomic; successful output only), `blocksSubmitted`
  (`framesSubmitted / blockFrames`).
- Errors/device: `deviceErrors` (negative backend returns), host-only
  `underrunEvents`/`underrunFrames` (mock `consumeFrames` shortfall),
  `overrunEvents`/`overrunFrames` (mock full-queue rejection),
  `drainCalls`/`drainedFrames` (mock drain). On PS4 these host-mock fields are
  compiled to 0: the OpenOrbis `AudioOut.h` exposes no device underrun counter.
- Commands/control: `commandsEnqueued`, `commandsApplied`, `commandsDropped`,
  `commandMaxDepth`, `commandsPending`, `pauses`, `resumes`, `seeks`.
- Clock mirror: `clockMediaFrames`, `mediaTimeSeconds`.

`framesRendered` can be up to one block ahead of `framesSubmitted` while a block
is in flight (the callback and counters update before `sceAudioOutOutput`
returns). Tests park the audio thread in blocking output before comparing
telemetry to device counters.

## Clock output for A/V sync

```cpp
struct Ps4AudioClockState {
  bool running; bool playing; uint32_t sampleRate;
  uint64_t mediaFrames;      // non-paused rendered frames
  uint64_t submittedFrames;  // frames accepted by the device
  double baseSeconds;        // latest queued Seek base
  double mediaTimeSeconds;   // baseSeconds + (mediaFrames - seekFrame) / 48000
  uint64_t underrunEvents;   // host mock only; 0 on PS4
};
using Ps4AudioClockObserver = void (*)(void* user, uint32_t sampleRate,
                                       uint64_t framesThisBlock);
```

- `mediaTimeSeconds` is driven by rendered media frames only: it advances once
  per non-paused block, freezes while paused (paused silence blocks do not
  advance it), and is re-anchored by queued `Seek` commands executed on the
  audio thread. The `(baseSeconds, seekFrame)` pair and `framesRendered` are
  published through a seqlock (`clockSeq_` odd while updating) so a reader never
  mixes a new seek base with an old frame anchor; the reader retries up to 64
  times and falls back to a consistent-enough load.
- `setClockObserver` registers an audio-thread callback invoked after gain/mute
  and the frame counters, once per non-paused block, with `48000` and the block
  frame count. It is the intended bridge to r09
  `dg::avsync::AudioMasterClock::onSamplesRendered(frames)` (atomics only, safe
  from the audio thread). For example:
  `static void bridge(void* u, uint32_t, uint64_t f) {
  static_cast<dg::avsync::AudioMasterClock*>(u)->onSamplesRendered(f); }`.
  Paused blocks do not call the observer, matching `AudioMasterClock` I7; a
  seek must be coordinated with `AudioMasterClock::seek()` on the control thread
  while the audio thread is quiescent (or queued/paced through the runtime),
  because `AudioMasterClock::seek/reset` reset its sample counter.
- `Ps4AudioClockState::submittedFrames` gives the device-side count (updated
  after `sceAudioOutOutput` succeeds) for c09/d11 `Ps4AudioOutClock`-style
  consumers; that class expects per-grain `submitGrain(frames, contentFrames)`
  calls and remains a separate device-timeline implementation. The runtime's
  `mediaTimeSeconds` is the rendered-media timeline, not the device-timeline
  underrun debt model.

## r20 audio service integration contract

`r20` (audio runtime integration: cue controller, mixer, real converted audio)
was still open and absent from `main` during s11 (`deps_ok=False`). Until it
lands, the runtime exposes two integration paths:

1. **Direct Mixer/CueController:** `openWithMixer(spec, &mixer)` or
   `openWithController(spec, &controller)`. Commands route bus gain/mute/stop
   into the source on the audio thread. `CueController::setBusMuted/busMuted`
   was added so `SetBusMuted` works without clobbering `busGain_`/duck
   envelopes.
2. **Callback bridge for r20:** `openWithCallback(spec, r20RenderFn, &service)`
   where `r20RenderFn(void*, float*, size_t)` wraps the r20 audio service's own
   offline-render/mixer state on the audio thread. Bus/stop commands are ignored
   in this mode (r20 owns its own state and command queue if it needs one);
   `Pause`/`Resume`/`Seek`, software output gain/mute, telemetry, hardware
   volume and the A/V clock still apply. r20 should expose a control-thread
   `render(float* stereo, size_t frames)` that is real-time safe and single-
   threaded, and must keep its service alive until `runtime.close()` returns.

When r20 lands it should own one `Ps4AudioRuntime` instance, feed it a 48 kHz
stereo render source, and route its game-thread requests through the runtime
command ring (or its own queue consumed inside the callback) rather than calling
`Mixer`/`CueController` directly while running. Sample-rate conversion for
non-48 kHz requests remains a caller/asset-pipeline responsibility (negotiation
reports `ConversionRequired`).

## Verification performed (host + PS4 cross-build only)

Toolchains: MinGW g++ 14.2.0 (`x86_64-posix-seh-rev2`), Clang 20.1.8 (MSVC
ABI), MSVC 19.44.35230 (VS 2022 Enterprise), CMake 3.31.6 + Ninja. OpenOrbis
v0.5.4 toolchain headers/libs extracted under
`%TEMP%\opencode\s11_openorbis\OpenOrbis\PS4Toolchain`;
`include\orbis\AudioOut.h` SHA-256
`A1832E3033F032B0630C2D5B6E5A897150A0EC4F27C5E7EE299AD66A69211348`.

Host builds (`DG_AUDIO_BUILD_TESTS=ON`, `-Wall -Wextra -Wpedantic` / `/W4
/permissive-`, zero warnings):

```powershell
cmake -S src\audio -B build\audio-s11-gcc -G Ninja -DCMAKE_BUILD_TYPE=Release -DDG_AUDIO_BUILD_TESTS=ON
cmake --build build\audio-s11-gcc
ctest --test-dir build\audio-s11-gcc --output-on-failure
build\audio-s11-gcc\dg_ps4_audio_runtime_tests.exe
# same with -DCMAKE_CXX_COMPILER=clang++ and (vcvars64) default cl.exe
```

Observed results:

| Build | CTest | `dg_ps4_audio_runtime_tests` | s02 `dg_ps4_audio_out_tests` | 50× repeat |
| --- | --- | --- | --- | --- |
| g++ 14.2.0 | 4/4 passed (0.19 s) | 10 suites, 5,730 checks, 0 failures | 10 tests, 26,867 checks, 0 failures | 0/50 failed |
| clang++ 20.1.8 | 4/4 passed (0.17 s) | 10 suites, 5,730 checks, 0 failures | passed | 0/50 failed |
| MSVC 19.44.35230 | 4/4 passed (0.17 s) | 10 suites, 5,730 checks, 0 failures | passed | 0/50 failed |

All timing-dependent test loops consume blocks with bounded `consumeBlock()`
results and assert once after the loop, so the check total is deterministic
across toolchains and runs (verified 20 identical runs per toolchain before the
50× stress runs).

Test suite coverage (`src/audio/tests/test_ps4_audio_runtime.cpp`, host-only;
`#error`s under `__ORBIS__`):

1. `negotiation` (40 checks) — Exact/ConversionRequired/Unsupported cases.
2. `command ring` (5,268 checks) — SPSC FIFO, wrap-around, full/empty, capacity
   256, invalid commands and drop counters.
3. `open validation and controls` (85 checks) — rejection paths, one-open rule,
   gain clamping/non-finite rejection, mute, telemetry basics.
4. `blocking thread, clock and lifecycle` (122 checks) — audio thread blocks in
   fake `sceAudioOutOutput` after filling the queue, observer/callback counts,
   telemetry vs device counters, stop/drain/close, restart.
5. `gain and mute` (25 checks) — software gain scaling/clamping, exact-zero
   mute while callbacks/clock continue, PCM verification.
6. `close while blocked` (15 checks) — `close()` wakes and joins a thread blocked
   in output without deadlock, drain runs, port closes.
7. `non-blocking overrun and queue drops` (52 checks) — full-queue BUSY path
   increments overrun/device-error telemetry and stops the thread; command ring
   saturation increments `commandsDropped`.
8. `mixer integration` (34 checks) — Mixer renders through runtime; queued bus
   gain/mute/stop apply on the audio thread; PCM matches expected mix.
9. `controller integration` (24 checks) — CueController render path + new
   `setBusMuted`/`busMuted` behavior through queued commands.
10. `paused start and seek clock` (65 checks) — startPaused emits silence blocks,
    pause/resume freezes/advances media clock, queued Seek re-anchors
    `mediaTimeSeconds`, source not called while paused.

PS4 cross-compile and link checks:

```powershell
# toolchain file: CMAKE_SYSTEM_NAME=Orbis, CMAKE_SYSTEM_PROCESSOR=x86_64,
# clang/clang++ target x86_64-pc-freebsd12-elf, CMAKE_TRY_COMPILE_TARGET_TYPE=STATIC_LIBRARY,
# CXX flags -isystem <OO>/include -isystem <OO>/include/c++/v1
cmake -S src\audio -B <tmp>\cmake-ps4-s11 -G Ninja `
  -DCMAKE_TOOLCHAIN_FILE=<tmp>\orbis-toolchain.cmake -DCMAKE_BUILD_TYPE=Release `
  -DDG_AUDIO_BUILD_TESTS=OFF -DOPENORBIS_INCLUDE_DIR=<OO>\include -DOPENORBIS_LIB_DIR=<OO>\lib
cmake --build <tmp>\cmake-ps4-s11      # 11/11 steps, exit 0

# manual PIE link of a runtime smoke main against the static archive
clang++ --target=x86_64-pc-freebsd12-elf -std=c++17 -fPIC -funwind-tables `
  -D_DEFAULT_SOURCE=1 -D__ORBIS__=1 -c -isysroot <OO> -isystem <OO>\include `
  -isystem <OO>\include\c++\v1 -I src\audio\include -Wall -Wextra -Wpedantic `
  -o <tmp>\ps4-link\smoke_main.o <tmp>\ps4-link\smoke_main.cpp   # exit 0, 0 warning bytes
ld.lld -m elf_x86_64 -pie --script <OO>\link.x --eh-frame-hdr `
  -o <tmp>\ps4-link\ps4_s11_smoke.elf <tmp>\ps4-link\smoke_main.o `
  <tmp>\cmake-ps4-s11\libdg_audio.a -L<OO>\lib -lc -lkernel -lc++ `
  -lSceAudioOut -lSceUserService <OO>\lib\crt1.o               # exit 0, stderr 0 bytes
```

Observed:

- `llvm-ar t libdg_audio.a` → 10 objects: `audio_types`, `audio_clip`,
  `audio_stream`, `mixer`, `wav_io`, `wav_backend`, `ps4_audio_out`,
  `ps4_audio_runtime`, `cue_manifest`, `cue_controller` (no fake, no tests).
  `ps4_audio_out_fake.cpp` is excluded and `dg_ps4_audio_runtime_tests` is not
  registered when tests are off/Orbis.
- `POSITION_INDEPENDENT_CODE ON` was added to the PS4 `dg_audio` target so
  `ld.lld` accepts the archive's `R_X86_64_32*` relocations in the PIE layout.
- `llvm-objdump -p ps4_s11_smoke.elf` → `NEEDED libkernel.so`,
  `NEEDED libSceAudioOut.so`, `NEEDED libSceUserService.so`;
  `llvm-readobj --dyn-symbols` → 61 dynamic symbols including imports
  `sceAudioOutInit`, `sceAudioOutOpen`, `sceAudioOutOutput`,
  `sceAudioOutSetVolume`, `sceAudioOutClose`, `sceUserServiceInitialize` plus
  libc++/pthread symbols (`pthread_create`, `pthread_join`, `nanosleep`, …)
  from `std::thread`; ELF size 2,010,472 bytes, SHA-256
  `14A8A06F034284B93A1DCABA5D022FEFECC6C9863DDE67A0A4AC094B7BF0BBB5`.
- `ps4_audio_runtime.cpp.obj` itself has no direct `sce*` imports; it references
  `Mixer`, `CueController`, `Ps4AudioOutBackend` and libc++ symbols only.
- CMake's `CMAKE_SYSTEM_NAME=Orbis` check builds a static library only; full
  executable link uses the manual `ld.lld` command above. **No PS4 hardware or
  emulator execution was performed.**

## Console verification steps

Prerequisites: PS4 test kit with a working homebrew launch path from the c12
pipeline (OpenOrbis `create-fself`/package flow or the team's `send_debug`), and
the audio module built into the test ELF with `__ORBIS__=1`,
`_DEFAULT_SOURCE=1`, `-fPIC`, linked with `SceAudioOut`/`SceUserService` as above.
Test source should be a synthetic 48 kHz stereo signal (e.g. a 440 Hz or 1 kHz
sine clip in `Mixer`/`CueController`, or `openWithCallback` producing a tone) —
never commit original game audio.

1. **Build & import check (already reproducible on host):** build the test ELF,
   then run `llvm-objdump -p <elf> | Select-String NEEDED` and
   `llvm-readobj --dyn-symbols <elf> | Select-String "Name: sce"` to confirm
   `libSceAudioOut.so`/`libSceUserService.so` and the six `sce*` imports.
2. **Open/start tone:** open `4000` / `44100` / `96000` / mono requests expect
   `open*()` to fail with `ConversionRequired`/`Unsupported` and no device call;
   open `{48000, 2}` with `Mixer` and port 0, start, play a steady tone for 10 s.
   Listen for clean continuous output. Read `telemetry()` once per second:
   expect `open=true`, `running=true`, `sampleRate=48000`, `channels=2`,
   `deviceErrors=0`, `framesSubmitted` advancing by ~48,000/s (± audio clock
   tolerance), `blocksSubmitted` advancing by ~46.875/s for 1024-frame blocks or
   ~187.5/s for 256-frame blocks; `framesRendered - framesSubmitted <= blockFrames`.
3. **Pause/resume + clock:** call `setPaused(true)`, wait ≥ 2 blocks: audio goes
   silent, `telemetry().paused=true`, `pausedBlocks` increases, `pauses=1`,
   `clockState().playing=false`, `mediaTimeSeconds` frozen (repeat reads equal);
   `setPaused(false)`: audio resumes, `resumes=1`, clock continues from the
   frozen value. `seek(10.0)` while playing: `seeks=1`, `clockState().baseSeconds
   ~= 10.0`, `mediaTimeSeconds ~= 10.0 + delta`.
4. **Gain/mute:** `setMuted(true)` → exact silence with `blocksSubmitted` still
   advancing; `setMuted(false)`; `setOutputGain(0.5f)` → audible -6 dB. Invalid
   `setOutputGain(NaN)`/`setOutputGain(-1)` rejected. Clock continues in all
   cases.
5. **Hardware volume:** `setVolume(0, 0)` → silence; `setVolume(32768, 32768)` →
   full scale; `setVolume(-1, 0)` / `setVolume(40000, 40000)` rejected.
   `telemetry().hardwareVolumeLeft/Right` reflects accepted values. Test calling
   `setVolume` between blocks while the audio thread is blocked in
   `sceAudioOutOutput` to check concurrent-call safety.
6. **Stop/drain/close/restart:** call `stop()` while playing and time it: expect
   return within ~1–2 block periods (one in-flight `sceAudioOutOutput` completes
   plus one `sceAudioOutOutput(handle, nullptr)` drain). No hang; a short drain
   flush is expected. Then `start()` (should resume cleanly), repeat open →
   start → stop → close 10×; confirm no leaked ports/handles and `deviceErrors=0`.
7. **Command queue / Mixer+CueController:** enqueue `SetBusGain`,
   `SetBusMuted`, `StopAllVoices`, `Pause`/`Resume`/`Seek` from the game thread
   while audio is running; observe effect at the next block boundary and
   `commandsEnqueued == commandsApplied` after a few blocks, `commandsDropped=0`.
   Confirm `CueController::setBusMuted` mutes/unmutes preserving bus gain.
8. **A/V sync clock:** register `Ps4AudioClockObserver` bridging to
   `dg::avsync::AudioMasterClock::onSamplesRendered(frames)`; verify observer
   frames accumulate at ~48,000/s, stop while paused, and that
   `clockState().mediaTimeSeconds` tracks the audible tone/seek positions. In
   the full game, verify video presentation against the audio master clock in
   normal play and after seek/scene changes.
9. **Stress/long run:** run ≥ 10 minutes of continuous playback with periodic
   commands, pause/resume and seeks; monitor `deviceErrors`, `lastDeviceError`,
   `commandsDropped`, audible glitches and `clockState().submittedFrames` vs
   `mediaFrames` drift. Test PS-button suspend/resume and headset/HDMI routing
   changes if the c12 harness supports them.

## Pending hardware checks

- **Blocking semantics/cadence of `sceAudioOutOutput(handle, block)`** for
  256..2048 frames (step 256): does it block per block (queue depth 1–2) or
  return immediately? If it returns early, the thread renders faster than real
  time and needs throttling (e.g. `sceAudioOutGetLastOutputTime`/sleep); current
  code assumes blocking and has no extra pacing.
- **Drain `sceAudioOutOutput(handle, nullptr)`**: exact blocking/wait semantics
  and duration on hardware; current code issues one drain after joining the
  thread on `stop()`.
- **Underrun observability:** OpenOrbis `AudioOut.h` exposes no device underrun
  counter, so PS4 telemetry always reports `underrunEvents=0`/`underrunFrames=0`;
  real underruns must be detected by ear/clock drift or a different SDK
  facility (not available here).
- **Hardware volume:** `sceAudioOutSetVolume` range/effect (0..32768 = 0 dB,
  stereo flags) and whether it may be called concurrently with
  `sceAudioOutOutput` on the same handle.
- **Thread scheduling:** default `std::thread` priority/affinity on PS4
  (OpenOrbis/libkernel pthreads) may be insufficient for glitch-free 256-frame
  blocks; consider raising priority if console tests show dropouts.
- **Suspend/resume, app background, route changes, `sceAudioOutInit` double-call
  and handle-validity edge cases** (inherited from s02 unknowns).
- **r20 integration:** once r20 lands, verify `openWithCallback`/`openWithController`
  against real converted assets and confirm callback real-time safety/no
  allocations in the r20 render path.

## Next steps / handoff

1. c12/integrator: wire `Ps4AudioRuntime` into the PS4 executable (replace direct
   s02 backend use) and execute the console verification steps above on a test
   kit; record results and adjust block size/pacing/priority if needed.
2. r20 owner: consume `Ps4AudioRuntime` with `openWithController` or
   `openWithCallback`; keep all game-thread control mutations on the command ring
   or r20's own queue drained inside the render callback; expose a 48 kHz stereo
   render function.
3. A/V sync owner: register `Ps4AudioClockObserver` → `AudioMasterClock::
   onSamplesRendered` (or poll `clockState()`) and coordinate seek with
   `AudioMasterClock::seek()` while audio is quiescent/queued.
4. Keep `useAudioThread=false` as the host `Ps4AudioOutBackend` default so s02's
   26,867-check suite stays deterministic; only `Ps4AudioRuntime` (and PS4
   builds) enable the threaded path.
