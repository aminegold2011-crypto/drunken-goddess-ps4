# PS4 AudioOut backend — implementation and verification (task s02)

## Overview

`dg::audio::Ps4AudioOutBackend` implements the d06 `AudioBackend` contract
(`src/audio/include/dg/audio/audio_backend.hpp`; the c10 design docs refer to the
sink concept as `AudioSink`, d06 implements it as `AudioBackend` with
`info/open/start/stop/close/isRunning/status`) using libSceAudioOut through the
OpenOrbis headers. It is selected at compile time:

- `__ORBIS__` defined -> real PS4 path (`sceAudioOutInit` / `sceAudioOutOpen` /
  `sceAudioOutOutput` / `sceAudioOutSetVolume` / `sceAudioOutClose` and
  `sceUserServiceInitialize`). The render loop runs on a `std::thread`; on
  OpenOrbis that links against the `pthread_*`/`nanosleep` exports in
  `libkernel.so`.
- `__ORBIS__` not defined -> deterministic host path using
  `FakePs4AudioOutDevice` and `S16StereoRingBuffer`. By default (`useAudioThread
  = false`) `start()` does not spawn a thread; host tests drive output explicitly
  through `pumpBlock()` and `fakeDevice().consumeFrames()`.

**Task s11 extension:** the production wrapper `dg::audio::Ps4AudioRuntime`
(header `ps4_audio_runtime.hpp`, source `ps4_audio_runtime.cpp`) forces the
audio-thread path (`useAudioThread = true`), uses a blocking mode of the host
fake (`blockingOutput = true`) that models `sceAudioOutOutput` waiting on a full
device queue, and adds an SPSC command queue, Mixer/CueController integration,
format negotiation, software gain/mute, telemetry and the A/V media clock. See
[`ps4_audio_runtime.md`](ps4_audio_runtime.md) for the full API, threading and
lifetime rules, telemetry, console verification steps and hardware unknowns.

The default block is **1024 frames of interleaved S16 stereo** (4096 bytes),
matching the s02 brief. Allowed sizes are 256..2048 in steps of 256, validated in
`open()`. This intentionally differs from c10's design default of 512 frames (and
from d06's generic `kDefaultBlockFrames = 256`): the s02 brief specifies 1024, so
`kPs4AudioOutDefaultBlockFrames = 1024`; `dg::audio::kDefaultBlockFrames` and the
existing mixer/WAV tests are unchanged. Any allowed size can be selected with
`Ps4AudioOutConfig::blockFrames`.

## Files

| Path | Purpose |
| --- | --- |
| `src/audio/include/dg/audio/ps4_audio_out_backend.hpp` | Public API, constants, error names, `Ps4AudioOutConfig`, host-only `S16StereoRingBuffer` / `FakePs4AudioOutDevice`, `Ps4AudioOutBackend` |
| `src/audio/ps4_audio_out_backend/ps4_audio_out.cpp` | Shared `AudioBackend` implementation + PS4 device calls compiled only under `__ORBIS__` |
| `src/audio/ps4_audio_out_backend/ps4_audio_out_fake.cpp` | Host-only ring buffer and fake device implementation |
| `src/audio/tests/test_ps4_audio_out.cpp` | Host test suite (`dg_ps4_audio_out_tests`) |
| `src/audio/CMakeLists.txt` | Guarded host/PS4 build wiring and CTest registration |
| `src/audio/src/audio_types.cpp` | Include-order fix (`<cstdlib>` before `<cmath>`) required by OpenOrbis's libc++/musl headers |

## OpenOrbis API evidence

Evidence was read from the official OpenOrbis v0.5.4 LLVM-18 toolchain release
(`toolchain-llvm-18.tar.gz`, 158,688,666 bytes, SHA-256
`3C7CD5BB593CA74FA1C13FD59F3938DC0FC07985167F7275063019E63ABE4526`), upstream
commit `0a1aaf9dd4a92695538bdeb09fb056d06dd11725`, and matches the hashes
recorded by c10 in `docs/ps4/audio_backend.md`:

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `include/orbis/AudioOut.h` | 3,098 | `A1832E3033F032B0630C2D5B6E5A897150A0EC4F27C5E7EE299AD66A69211348` |
| `include/orbis/_types/audio_out.h` | 859 | `4D8AD467EB767BB7917251AA1DAAE34E4E76B425F9F16A7023D30000BA4C4674` |
| `include/orbis/_types/user.h` | 1,597 | `2CAF5B5C8DEA7AAEBAAB827169D838717FD1DC12188349237092BC27643692A4` |
| `include/orbis/UserService.h` | 15,414 | `251076B4443A4D8E286D953B61710AEB81F99C7C4F58896F6F3C4F5354F8C35F` |
| `samples/audio-wav/audio-wav/main.cpp` | 2,241 | `3A2821DCEC088B09FD743206729BD325D82F6FB740795AAF0DBC693E67268FCD` |
| `lib/libSceAudioOut.so` (linker stub) | 21,336 | `256CCD178F44B443A6CB43F4FD27305FCC4F8468C6BB946DCA78D96273C105C7` |

### Functions used (all declared in those OpenOrbis headers)

```cpp
// <orbis/UserService.h>
int32_t sceUserServiceInitialize(void *);
// <orbis/AudioOut.h>
int32_t sceAudioOutInit(void);
int32_t sceAudioOutOpen(OrbisUserServiceUserId UserId, enum OrbisAudioOutPort,
                        int32_t, uint32_t length, uint32_t sample_rate,
                        uint32_t param_type);
int32_t sceAudioOutOutput(int32_t, const void *);
int32_t sceAudioOutSetVolume(int32_t, int32_t, int32_t *);
int32_t sceAudioOutClose(int32_t);
```

The same `_types/audio_out.h` also defines `OrbisAudioOutPostState`,
`OrbisAudioOutSystemState`, `OrbisAudioOutMasteringStatesHeader`, and
`OrbisAudioOutOutputParam { int32_t handle; const void *pointer; }`; this
backend uses only scalar-parameter prototypes, so none of those structs are
passed to the device. No other `sceAudioOut*` symbol is called. In particular
there is no `sceAudioOutTerm` in the OpenOrbis `AudioOut.h`; process exit
releases the remaining state. `ps4_audio_out.cpp` also has `static_assert`s that
`ORBIS_AUDIO_OUT_PORT_TYPE_MAIN == 0`,
`ORBIS_AUDIO_OUT_PARAM_FORMAT_S16_STEREO == 1` and
`ORBIS_USER_SERVICE_USER_ID_SYSTEM == 0xFF`, so a header change fails compilation.

### NIDs (verified by `tools/audio/verify_ps4_audio_nids.py`)

The source links by symbol name through the OpenOrbis stub libraries; the loader
resolves the NID hashes at load time. Re-running
`python tools/audio/verify_ps4_audio_nids.py` in this task printed:

```text
== shadPS4 full audioout RegisterLib table: 71/71 matched ==
Constants:
  SAMPLE_RATE_HZ       = 48000 (only rate accepted by PS4 AudioOut per third-party emulators)
  ALLOWED_BLOCK_FRAMES = 256..2048 step 256
  VOLUME_0DB           = 32768 (1 << 15)
PASS: 23 curated symbols verified (shadPS4 NIDs, sceUserServiceInitialize from userservice.cpp); 71/71 shadPS4 audioout RegisterLib exports matched; 10/10 required symbols match fpPS4 u64 NIDs.
```

| Symbol | NID (curated, shadPS4/fpPS4) |
| --- | --- |
| `sceAudioOutInit` | `JfEPXVxhFqA` |
| `sceAudioOutOpen` | `ekNvsT22rsY` |
| `sceAudioOutOutput` | `QOQtbeDqsT4` |
| `sceAudioOutClose` | `s1--uE9mBFw` |
| `sceAudioOutSetVolume` | `b+uAV89IlxE` |
| `sceUserServiceInitialize` | `j3YMu1MVNNo` |

### Constants and attributes

| Item | Value used | Evidence |
| --- | --- | --- |
| Sample rate / channels | 48000 Hz, 2 channels interleaved | OpenOrbis sample; `AudioSpec` validation in `open()` |
| Port type | `ORBIS_AUDIO_OUT_PORT_TYPE_MAIN` = 0 | **CONFIRMED** OpenOrbis `_types/audio_out.h` (`enum OrbisAudioOutPort`) |
| Format | `ORBIS_AUDIO_OUT_PARAM_FORMAT_S16_STEREO` = 1 | **CONFIRMED** OpenOrbis `_types/audio_out.h` |
| User id | `ORBIS_USER_SERVICE_USER_ID_SYSTEM` = 0xFF | **CONFIRMED** OpenOrbis `_types/user.h` + sample |
| Call order | `sceUserServiceInitialize(NULL)` -> `sceAudioOutInit()` -> `sceAudioOutOpen(...)` -> `sceAudioOutOutput(...)`; shutdown `sceAudioOutOutput(handle, NULL)` -> `sceAudioOutClose(handle)` | **CONFIRMED** OpenOrbis `samples/audio-wav/audio-wav/main.cpp` |
| `output(NULL)` meaning | OpenOrbis sample comment: `NULL: wait for completion` | **CONFIRMED** sample comment; actual blocking/queue behavior on hardware **UNKNOWN** |
| Allowed block lengths | 256, 512, 768, 1024, 1280, 1536, 1792, 2048 frames | 256 **CONFIRMED** by sample; full list **THIRD-PARTY** (fpPS4 explicit list, shadPS4 range/multiple check via c10) |
| Handle | Negative int32 = error, non-negative = handle | c10 design decision (sample rejects `<= 0`; shadPS4 uses handles); `open()` treats `rc < 0` as failure as c10 specifies |
| `sceAudioOutOutput` return | `< 0` error, `>= 0` success; exact non-negative value not relied on | Sample checks `< 0`; emulators differ (**THIRD-PARTY** via c10) |
| Volume scale / flags | 0..32768 (`32768 == 0 dB`, `1 << 15`); flags L=1, R=2, stereo=3; `volumes[0]=L`, `volumes[1]=R` | **THIRD-PARTY** shadPS4/fpPS4 via c10; not in OpenOrbis headers |
| `sceAudioOutInit` double call | `0x8026000E ALREADY_INIT` | **THIRD-PARTY** fpPS4; backend treats `0` or `ALREADY_INIT` as success and calls init once per process under a static atomic |
| Error codes | `0x80260001`..`0x80260016` names in header | **THIRD-PARTY** fpPS4/shadPS4 via c10 |
| `sceAudioOutSetVolume` concurrency | Allowed while render thread calls `sceAudioOutOutput` | **UNVERIFIED** assumption; c10 only forbids concurrent `sceAudioOutOutput` on one handle |

`Ps4AudioOutConfig::portNo` defaults to 0 (the OpenOrbis sample's third
`sceAudioOutOpen` argument). `deviceQueueBlocks` defaults to 4 and is used only
by the host fake; it is not validated on PS4.

## Lifecycle and threading

- `open(spec, callback, user, error)` validates callback, 48000 Hz, stereo,
  block size, `portNo >= 0`, volumes 0..32768, and (host only)
  `deviceQueueBlocks > 0`. It resets session atomics, initializes the audio
  system (once), opens the MAIN port, allocates the float block (2 floats per
  frame) and two alternating S16 stereo blocks, then applies the initial
  hardware volume if `applyHardwareVolume` is true (`{32768, 32768}` by default).
  It does not start output. On failure it closes a port it just opened, clears
  buffers and records the negative device code in `lastDeviceError()`/`errors`.
- `start()` requires an open, non-running backend. On PS4 it sets the atomic
  flags and spawns `std::thread` running `renderAndSubmitBlock()` until the stop
  flag is set or a device error occurs. On host it only sets the flags; no
  thread is created.
- `stop()` is idempotent per start session: it sets `stopRequested_`, joins the
  PS4 thread, then drains once with `sceAudioOutOutput(handle, nullptr)` (on host
  `FakePs4AudioOutDevice::output(handle, nullptr)`), clearing the running flag.
  Calling `stop()` twice does not drain twice; a later `start()` re-arms draining.
- `close()` is idempotent: it calls `stop()` if open, joins any thread, calls
  `sceAudioOutClose(handle)` (host `fakeDevice_.close`), clears buffers/callback
  and marks the backend closed. It may be reopened afterwards (host fake keeps
  its `initialized_` state; PS4 system init is process-global).
- Real-time audio-thread rule: `renderAndSubmitBlock()` only invokes the render
  callback, converts with `convertFloatToPcm16()`, calls `platformOutput()`, and
  updates preallocated buffers + atomics. No heap allocation, locks or I/O.
  Two alternating S16 blocks protect against a driver that returns before DMA
  has consumed the previous buffer.
- `status()` reports `open`, `running`, `callbacks`, `framesRendered`,
  `framesOutput`, `errors`. `underruns` is populated from the host fake's
  `underrunEvents()`; on PS4 it stays 0 because OpenOrbis exposes no underrun
  counter (and `Ps4AudioOutBackend` does not invent one).
- `setVolume(left, right)` validates 0..32768 before calling the device. A
  negative device return increments `errors`, records `lastDeviceError()`, and
  leaves the previously stored volume unchanged. On success it stores the new
  left/right values.
- `info()` returns name `"ps4-audioout"`, `BackendKind::RealtimeDevice`,
  spec `{48000, 2}`, `preferredBlockFrames = config.blockFrames`,
  `SampleFormat::Int16`, `realtime = true`.

## Host fake device and ring buffer

`S16StereoRingBuffer` is a fixed-capacity ring of interleaved S16 stereo frames
with all-or-nothing writes (rejects writes larger than `freeFrames()`), short
reads, and `clear()`. `capacityFrames == 0` throws `std::invalid_argument`.

`FakePs4AudioOutDevice(queueBlocks)` models the libSceAudioOut subset used by the
backend plus deterministic playback:

| Operation | Behavior | Counters |
| --- | --- | --- |
| `init()` | First call returns 0 and sets `initialized_`; subsequent calls return `0x8026000E ALREADY_INIT` | `initCalls` |
| `open(length, rate, format)` | Requires init, no open port, allowed length 256..2048 step 256, rate 48000, format 1; allocates `queueBlocks * length`-frame ring, returns handle >= 1; resets per-session stats and volume to 0 dB | `openCalls` |
| `output(handle, data)` with data | Validates handle; requires room for one whole block; copies block into ring and returns `blockFrames`; if full returns `0x80260002 BUSY` and drops the block | `outputCalls`, `submittedBlocks/Frames`, `overrunEvents/Frames` |
| `output(handle, nullptr)` (drain) | Clears queued frames and returns 0 | `outputCalls`, `drainCalls`, `drainedFrames` |
| `setVolume(handle, flags, vols)` | Validates handle, flags (1=L, 2=R, 3=both), null pointer, and only enabled channels in 0..32768; returns 0 or `INVALID_PORT`/`INVALID_POINTER`/`INVALID_FLAG`/`INVALID_VOLUME` | `setVolumeCalls`, `volumeLeft/Right` |
| `close(handle)` | Validates handle, closes port, drops queued frames, resets `blockFrames_` | `closeCalls` |
| `consumeFrames(out, frames)` | Pops up to `frames` from the ring into `out`; missing frames are zero-filled (silence) and counted as an underrun event/frames; returns real frames popped | `consumedFrames`, `underrunEvents/Frames` |

The fake's full-queue `BUSY`/overrun behavior is a deterministic finite-queue
model for host tests. On hardware `sceAudioOutOutput` is expected to block when
the queue is full (c10 section 5.4); that behavior is **UNKNOWN/unverified** and
is not emulated as blocking on host because the single-threaded tests need a
deterministic return. A host test that keeps the queue full (`deviceQueueBlocks
= 2`, three `pumpBlock()` calls) verifies the failed third call sets `running_ =
false`, increments `errors`, records `lastDeviceError() == BUSY`, and does not
advance `framesOutput`; the render callback sample count still includes the
dropped block (`callbacks = 3`, `framesRendered = 3072`, `framesOutput = 2048`).

## CMake integration (`src/audio/CMakeLists.txt`)

- `DG_AUDIO_BUILD_TESTS` (default `ON`): builds `dg_audio_tests` and, for host
  builds only, `dg_ps4_audio_out_tests` (registered with CTest).
- `DG_AUDIO_PS4_TARGET` is set when `CMAKE_SYSTEM_NAME STREQUAL "Orbis"` or
  `DG_TARGET_PS4` is true or `DG_AUDIO_ENABLE_PS4=ON` (explicit override).
- Host branch (`DG_AUDIO_PS4_TARGET` false): `dg_audio` compiles
  `ps4_audio_out.cpp` (fake implementation) + `ps4_audio_out_fake.cpp`; no
  OpenOrbis headers or libraries are referenced.
- PS4 branch (`DG_AUDIO_PS4_TARGET` true):
  - skips `ps4_audio_out_fake.cpp` and the host-only test target;
  - adds `PUBLIC __ORBIS__=1` (unless already in `CMAKE_CXX_FLAGS`). Public is
    required because `__ORBIS__` changes the `Ps4AudioOutBackend` class layout
    (`std::thread` member vs host `fakeDevice_` member). OpenOrbis clang does
    **not** predefine `__ORBIS__` for `--target=x86_64-pc-freebsd12-elf`;
  - adds `PUBLIC _DEFAULT_SOURCE=1`. OpenOrbis's musl-derived libc headers hide
    POSIX declarations (`nanosleep`, `locale_t`, `isascii`, ...) when
    `-std=c++17` defines `__STRICT_ANSI__` (the module sets `CXX_EXTENSIONS
    OFF`); `_DEFAULT_SOURCE` keeps them visible;
  - `OPENORBIS_INCLUDE_DIR` (cache path) is added as a PRIVATE include directory
    for `<orbis/AudioOut.h>` / `<orbis/UserService.h>`;
  - `OPENORBIS_LIB_DIR` (cache path) is added as a PUBLIC link directory and
    `SceAudioOut` / `SceUserService` are PUBLIC link libraries (OpenOrbis stubs
    `libSceAudioOut.so`, `libSceUserService.so`).
- `src/audio/src/audio_types.cpp` includes `<cstdlib>` before `<cmath>` because
  OpenOrbis's libc++ `<cmath>` does `using ::abs;` while its musl-derived
  `<math.h>` does not declare `abs`; harmless on host toolchains.

## Verification performed (not executed on PS4 hardware)

Host (Windows, CMake 3.31.6, Ninja):

```powershell
cmake -S src\audio -B build\audio-s02-gcc -G Ninja -DCMAKE_CXX_COMPILER=g++ -DCMAKE_BUILD_TYPE=Release
cmake --build build\audio-s02-gcc
ctest --test-dir build\audio-s02-gcc --output-on-failure
# 2/2 tests passed: dg_audio_tests (existing 11 tests), dg_ps4_audio_out_tests
.\build\audio-s02-gcc\dg_ps4_audio_out_tests.exe
# Summary: 10/10 tests passed, 26867 checks, 0 failures
```

The same configure/build/ctest with `-DCMAKE_CXX_COMPILER=clang++` (build
`build\audio-s02-clang`) also passed 2/2 tests. Both host toolchains compile with
`-Wall -Wextra -Wpedantic` without warnings. Host tests cover:

1. `ring_buffer_semantics` — capacity validation, all-or-nothing writes, wrap,
   short reads, clear.
2. `fake_device_semantics` — init/AlreadyInit, open validation (sizes, rate,
   format), port-full, output/drain, overrun BUSY, volume flags/range/pointer,
   close/reopen, counters.
3. `constants_and_error_names` — OpenOrbis/third-party constants and all error
   name mappings.
4. `backend_open_and_info` — info fields, 1024 default, invalid block/port/queue/
   volume/spec/callback rejection, double open, start/stop/close idempotence.
5. `backend_block_pcm_matches_mixer` — 2 x 1024-frame blocks rendered through
   `Mixer` in the callback -> `convertFloatToPcm16` -> fake ring -> consumed S16
   PCM is **bit-identical** (0 mismatches over 4096 samples) to
   `Mixer::renderInt16()` on an identically configured reference mixer.
6. `backend_ring_overrun` — 2-block queue, third 1024-frame block fails with
   `BUSY`/`0x80260002`, counters and state verified, previously queued blocks
   intact.
7. `backend_underrun_and_drain` — partial consume of 600 frames from one 1024
   block, then 1024-frame consume short-reads 424 + zero-fills 600 and counts
   one underrun event/600 underrun frames; empty-ring consume zero-fills 256 and
   counts another; stop drains queued 1024 frames once; restart/stop drains again.
8. `backend_volume` — initial 0 dB SetVolume call on open, setVolume success,
   invalid range rejection without device call, device failure propagation when
   the port is closed behind the backend, `applyHardwareVolume=false`, closed
   rejection.
9. `backend_stop_close_restart` — close while running stops/drains/closes,
   double close idempotent, reopen resets session stats, host init once per
   backend, fresh backend initializes its own fake once.
10. `backend_block_size_matrix` — every allowed size 256/512/768/1024/1280/1536/
    1792/2048: open, callback frame count, ring capacity, S16 sample-for-sample
    conversion check, consume, drain, close.

NID check:

```powershell
python tools\audio\verify_ps4_audio_nids.py
# exit 0; see PASS line above
```

PS4 cross-compile and link with OpenOrbis v0.5.4 (LLVM/clang 20.1.8 + lld from
`C:\Program Files\LLVM\bin`, host cross-build, **not executed on hardware**):

```powershell
# <OO> = extracted toolchain-llvm-18 root
clang++ --target=x86_64-pc-freebsd12-elf -std=c++17 -fPIC -funwind-tables `
  -D_DEFAULT_SOURCE=1 -D__ORBIS__=1 -c `
  -isysroot <OO> -isystem <OO>\include -isystem <OO>\include\c++\v1 `
  -I src\audio\include -Wall -Wextra -Wpedantic `
  -o <tmp>\ps4_audio_out.o src\audio\ps4_audio_out_backend\ps4_audio_out.cpp
# same flags for src\audio\src\audio_types.cpp and a tiny smoke main calling
# open/start/setVolume/stop/close (no warnings, exit 0).
ld.lld -m elf_x86_64 -pie --script <OO>\link.x --eh-frame-hdr `
  -o <tmp>\ps4_smoke.elf -L<OO>\lib -lc -lkernel -lc++ -lSceAudioOut -lSceUserService `
  <OO>\lib\crt1.o <tmp>\ps4_audio_out.o <tmp>\audio_types.o <tmp>\ps4_smoke_main.o
# exit 0; ELF 1,808,432 bytes, SHA-256 2101897F5E62D65F54D00F2B44273FDACF9198AEFA8489795841AE33B5459B8B
```

Observed link evidence:

- `llvm-nm -u ps4_audio_out.o` lists exactly these undefined PS4 imports:
  `sceAudioOutClose`, `sceAudioOutInit`, `sceAudioOutOpen`, `sceAudioOutOutput`,
  `sceAudioOutSetVolume`, `sceUserServiceInitialize`.
- `llvm-readobj --dyn-symbols ps4_smoke.elf` shows those six as undefined dynamic
  functions; `llvm-objdump -p ps4_smoke.elf` shows
  `NEEDED libkernel.so`, `NEEDED libSceAudioOut.so`,
  `NEEDED libSceUserService.so`.
- The linked ELF also imports `pthread_create`, `pthread_join`, `pthread_detach`,
  `pthread_key_create`, `nanosleep`, etc.; `libkernel.so` exports
  `pthread_create`, `pthread_join`, `pthread_detach`, `pthread_key_create`, and
  `nanosleep` (used by `std::thread`/libc++ `__threading_support`).
- `libSceAudioOut.so` is an OpenOrbis linker stub (symbols at small offsets,
  e.g. `sceAudioOutClose` at `0x2032`), which is why the final ELF keeps the
  imports and records `DT_NEEDED` for the runtime loader.

CMake PS4-branch check (temporary toolchain file, static library target only):

```powershell
# temp toolchain: CMAKE_SYSTEM_NAME=Orbis, clang++ target x86_64-pc-freebsd12-elf,
# CMAKE_TRY_COMPILE_TARGET_TYPE=STATIC_LIBRARY, sysroot/include flags,
# CMAKE_CXX_FLAGS_INIT includes -isystem <OO>/include and <OO>/include/c++/v1
cmake -S src\audio -B <tmp>\cmake-ps4-build -G Ninja `
  -DCMAKE_TOOLCHAIN_FILE=<tmp>\orbis-toolchain.cmake -DCMAKE_BUILD_TYPE=Release `
  -DDG_AUDIO_BUILD_TESTS=OFF `
  -DOPENORBIS_INCLUDE_DIR=<OO>\include -DOPENORBIS_LIB_DIR=<OO>\lib
cmake --build <tmp>\cmake-ps4-build
```

Result: configure exit 0, build exit 0, `libdg_audio.a` contains 7 objects
(`audio_types`, `audio_clip`, `audio_stream`, `mixer`, `wav_io`, `wav_backend`,
`ps4_audio_out`; **no** `ps4_audio_out_fake`), `build.ninja` uses
`DEFINES = -D_DEFAULT_SOURCE=1 -D__ORBIS__=1`, and the CMake-built
`ps4_audio_out.cpp.obj` has the same six undefined `sce*` imports. This check
used `CMAKE_TRY_COMPILE_TARGET_TYPE=STATIC_LIBRARY`; a full PS4 CMake executable
link (with `ld.lld`, `link.x`, `crt1.o`) was not run through CMake here — the
manual `ld.lld` command above linked the same objects and libraries successfully.
No PS4 hardware or emulator run was performed.

## Uncertain constants / not verified on hardware

- **Blocking / queueing of `sceAudioOutOutput(handle, block)`:** OpenOrbis sample
  calls `sceAudioOutOutput(audio, NULL)` before every block, while c10 selected a
  single blocking `sceAudioOutOutput(handle, block)` in steady state and one
  `NULL` drain at shutdown. The PS4 render thread follows c10. If hardware returns
  immediately without blocking (or with a queue depth different from 1-2 blocks),
  the thread will render faster than real time; c12 must measure actual pacing
  and, if needed, add throttling using `sceAudioOutGetLastOutputTime`/sleep.
- **Drain semantics:** `sceAudioOutOutput(handle, nullptr)` is documented only by
  the sample comment `NULL: wait for completion`; exact blocking/return behavior
  is unknown (shadPS4 blocks/returns 0; fpPS4 no-ops). Our `stop()` joins the
  render thread before issuing one drain.
- **`sceAudioOutInit` double-call:** `ALREADY_INIT` (`0x8026000E`) is accepted as
  success based on fpPS4 evidence; hardware behavior when another module already
  initialized AudioOut is unverified.
- **Handle range:** `open()` treats negative return as error (c10 decision);
  the sample rejects `<= 0`, so whether handle 0 is ever valid is unverified.
- **Allowed block sizes:** 256..2048 step 256 is fpPS4/shadPS4 evidence; only 256
  is shown in the OpenOrbis sample. 1024 is the task-required default and needs
  hardware validation.
- **Volume scale/flags/pointer order (`sceAudioOutSetVolume`):** 0..32768 = 0 dB,
  flags 1=L/2=R/3=stereo, `volumes[]` as L,R are third-party evidence only.
  Whether SetVolume may run concurrently with `sceAudioOutOutput` on the same
  handle is unverified; call it from the control thread (typically before
  `start()` or between blocks in game code).
- **Error code table `0x80260001`..`0x80260016`:** third-party (fpPS4/shadPS4),
  not in OpenOrbis headers; only the negative/error-vs-success sign and observed
  emulator codes are relied on in logic.
- **PS4 runtime thread/device behavior:** ELF links `pthread_*`/`nanosleep` to
  `libkernel.so` and the six `sce*` imports to the stubs, but the ELF was not
  executed. Suspend/resume, port route changes, system volume interaction and
  long-run stability remain for c12 console testing.

## Next steps (c12 / integrator)

1. Run a PS4 hardware smoke test on the linked ELF path: open MAIN port with
   1024 frames, play a known 48 kHz S16 stereo tone, verify audible output,
   `start()`/`stop()`/restart/close, and measure CPU/latency.
2. Measure `sceAudioOutOutput` blocking/queue depth for 256..2048 block sizes and
   confirm the 1024-frame default is glitch-free; compare with 512 if underruns
   appear.
3. Confirm `sceAudioOutSetVolume` effect, allowed volume range and concurrent-call
   safety on hardware.
4. When the root runtime wires `src/audio` into the PS4 executable, ensure the
   PS4 toolchain file supplies `OPENORBIS_INCLUDE_DIR`/`OPENORBIS_LIB_DIR`,
   `link.x`, `crt1.o`, and links `SceAudioOut`/`SceUserService` (already PUBLIC
   on `dg_audio`), and keeps `__ORBIS__=1`/`_DEFAULT_SOURCE=1` PUBLIC definitions.
