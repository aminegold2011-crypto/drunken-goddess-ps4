# dg_audio — clean-room audio mixer core (task d06)

Dependency-free C++17 software mixer for the Drunken Goddess Reflux PS4 port.
It has **no third-party libraries, no vendored decoders, and no game assets**; all
audio enters as decoded float PCM (`AudioClip` / `AudioStream`) and can leave as
48 kHz stereo float32 or int16 PCM, either in memory or through a host WAV file
backend. The same `AudioBackend` contract is the integration point for the PS4
AudioOut backend: `Ps4AudioOutBackend` (task s02) is implemented in
`ps4_audio_out_backend/` with a `__ORBIS__` libSceAudioOut path and a deterministic
host fake device (see [`docs/audio/PS4_AUDIO_BACKEND.md`](../../docs/audio/PS4_AUDIO_BACKEND.md)
for the original design contract and
[`docs/audio/ps4_audio_out_backend.md`](../../docs/audio/ps4_audio_out_backend.md)
for implementation, OpenOrbis evidence and verification).

## Layout

```text
src/audio/
  CMakeLists.txt
  include/dg/audio/
    audio_types.hpp     sample formats, AudioSpec, float<->PCM16 conversion
    audio_clip.hpp      immutable in-memory interleaved float clip (one-shot source)
    audio_stream.hpp    pull-based streaming source + MemoryAudioStream adapter
    mixer.hpp           buses, voices, renderFloat/renderInt16, stats
    audio_backend.hpp   backend contract shared by host WAV and PS4 AudioOut
    wav_io.hpp          streaming RIFF/WAVE writer + reader (PCM16 / IEEE float32)
    wav_backend.hpp     AudioBackend implementation writing a WAV file offline
    cue_manifest.hpp    compact cue manifest data model + JSON/file loader
    cue_controller.hpp  SC/CS cue controller (BGM slots, SE pool, voice queue, ducking)
    ps4_audio_out_backend.hpp  Ps4AudioOutBackend, config, host S16 ring/fake device
    ps4_audio_runtime.hpp      s11 production runtime: negotiation, command ring, clock, telemetry
    audio_catalog.hpp          r20 catalog: cue asset ID -> registry path + PCM metadata (pure JSON)
    asset_registry_audio_provider.hpp  r20 CueAssetProvider over AssetRegistry (LRU clips, chunked streams)
    audio_service.hpp          r20 runtime AudioService: command/result/event rings, render callback, stats
  ps4_audio_out_backend/
    ps4_audio_out.cpp        backend lifecycle/thread + OpenOrbis sceAudioOut calls under __ORBIS__
    ps4_audio_out_fake.cpp   host-only ring buffer and thread-safe blocking FakePs4AudioOutDevice
    ps4_audio_runtime.cpp    s11 runtime: audio thread integration, commands, gain/mute, clock
  src/
    audio_types.cpp, audio_clip.cpp, audio_stream.cpp, mixer.cpp,
    wav_io.cpp, wav_backend.cpp, cue_manifest.cpp, cue_controller.cpp,
    audio_catalog.cpp, asset_registry_audio_provider.cpp, audio_service.cpp
  tests/test_audio.cpp                mixer/WAV/backend host tests (11 tests, 147,751 checks)
  tests/test_ps4_audio_out.cpp        host PS4 AudioOut backend tests (10 tests, 26,867 checks)
  tests/test_ps4_audio_runtime.cpp    host PS4 audio runtime tests (10 suites, 5,730 checks)
  tests/test_cue_controller.cpp       cue manifest/controller tests (17 tests, 6,351 checks)
  tests/test_audio_service.cpp        r20 offline-render tests (12 suites, 3,265 checks; build-dir fixture)

data/audio/audio_cue_manifest.json   compact derived cue manifest (no media)
data/audio/audio_catalog.json        r20 derived catalog: 890 x02/g05 assets (metadata only, 73 streams)
../../tools/audio/build_cue_manifest.py  deterministic manifest generator
../../tools/audio/build_audio_catalog.py r20 deterministic catalog generator + --check verifier
../../tests/audio/make_audio_service_fixture.py  build-dir synthetic fixture for r20 tests
```

CMake targets: static library `dg_audio` (alias `dg::audio`), `dg_audio_service`
(r20: `dg_audio` + `dgpack` + `dg_text` + catalog/provider/service; built in the
root project when `dgpack` and `dg_text` targets exist) and, when
`DG_AUDIO_BUILD_TESTS=ON` (default), executables `dg_audio_tests`,
`dg_ps4_audio_out_tests` and `dg_ps4_audio_runtime_tests` (host builds only),
`dg_audio_cue_tests` and `dg_audio_service_tests` (host builds only), all
registered with CTest. `dg_audio` is also built as part
of the root project (`add_subdirectory(src/audio)`); `DG_BUILD_TESTS=ON` enables
the tests there as well. On PS4/Orbis builds (`CMAKE_SYSTEM_NAME=Orbis`,
`DG_TARGET_PS4`, or `DG_AUDIO_ENABLE_PS4=ON`) the target compiles the real
`__ORBIS__` device path with `POSITION_INDEPENDENT_CODE ON`, defines
`__ORBIS__=1` and `_DEFAULT_SOURCE=1` publicly, skips the host fake/tests, and
links `SceAudioOut`/`SceUserService` (set
`OPENORBIS_INCLUDE_DIR`/`OPENORBIS_LIB_DIR`). See
[`docs/audio/ps4_audio_out_backend.md`](../../docs/audio/ps4_audio_out_backend.md)
for exact OpenOrbis header citations, commands and hardware-unknown items, and
[`docs/audio/ps4_audio_runtime.md`](../../docs/audio/ps4_audio_runtime.md) for
the s11 runtime, threading/lifetime rules, telemetry, clock and console checks.

## Build and test

Any C++17 compiler works. Verified locally on Windows with MinGW g++ 14.2.0,
Clang 19.1.5 (MSVC ABI) and MSVC 19.44.35230 (VS 2022 Enterprise), all using
CMake 3.31.6 + Ninja and `-Wall -Wextra -Wpedantic` / `/W4 /permissive-` with
zero warnings.

```powershell
# MinGW g++
cmake -S src\audio -B build\audio-gcc -G Ninja -DCMAKE_CXX_COMPILER=g++ -DCMAKE_BUILD_TYPE=Release
cmake --build build\audio-gcc
ctest --test-dir build\audio-gcc --output-on-failure

# MSVC (from a vcvars64 environment)
cmake -S src\audio -B build\audio-msvc -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build\audio-msvc
build\audio-msvc\dg_audio_tests.exe --out-dir build\audio-msvc\test_output
```

The test executables accept `--out-dir <dir>` (default `test_output`) and write
generated WAV files there. `dg_ps4_audio_out_tests` needs no arguments and runs
the deterministic PS4 fake backend suite (10 tests / 26,867 checks; default
block 1024 frames S16 stereo, 256..2048 step 256 allowed).
`dg_ps4_audio_runtime_tests` needs no arguments and runs the threaded runtime
mock suite (10 suites / 5,730 checks on g++ 14.2.0, Clang 20.1.8 and MSVC
19.44.35230; `ctest` 4/4 targets pass on all three, 50× repeat runs 0 failures).
`dg_audio_cue_tests`
locates `data/audio/audio_cue_manifest.json` through the CMake-baked
`DG_AUDIO_CUE_MANIFEST_PATH`, the `DG_AUDIO_CUE_MANIFEST_PATH` environment
variable, or relative fallbacks (override with `--manifest <path>`; see
`--help`). Build outputs (`build/`) and `.wav` files are git-ignored and must
never be committed.

Regenerate the committed cue manifest (byte-identical output, 125,487 bytes,
SHA-256 `2d0a4858e23551807c5533aa64a36a3396aaf4e8909f71bda5042e98bafc4fa3`):

```powershell
# from the repo root:
python tools\audio\build_cue_manifest.py `
  --source analysis\audio\audio_cues.json `
  --out data\audio\audio_cue_manifest.json
```

### Generated reference WAV hashes (build artifacts, not committed)

`dg_audio_tests` renders a deterministic 0.5 s (24,000-frame, 48 kHz stereo)
reference mix of synthetic tones through `WavFileBackend`:

| File | Format | Bytes | SHA-256 |
| --- | --- | --- | --- |
| `reference_mix_int16.wav` | PCM16, 48 kHz, stereo, 44-byte header | 96,044 | `d31e342386e5005687bc318751692a17594e64b2c3636425f6aea86e1af093e1` |
| `reference_mix_float32.wav` | IEEE float32, 48 kHz, stereo, 58-byte header | 192,058 | `43563dd82ab44b7a2927da19a2e52ad7d9bbf4b1934fedf183dbc1a7e29a2295` |

Both hashes are byte-identical across the three local toolchains (g++, clang++,
MSVC) and the PCM16 file parses with Python's standard `wave` module
(2 channels, sample width 2, 48,000 Hz, 24,000 frames, sample range
-10,718..+10,718, RMS 0.122223).

## Mixer behavior

### Buses and routing

`BusId` = `Master(0)`, `BGM(1)`, `SFX(2)`, `Voice(3)`, `UI(4)`.
`BGM/SFX/Voice/UI` are named after the cooked game audio packages
(`SC_BGM`, `SC_SE`, `SC_Voice`, `SC_Master`) plus a dedicated `UI` bus.

- Each voice accumulates into its target bus in insertion/slot order.
- Non-master buses are summed with `effectiveGain = muted ? 0 : clamp(volume, 0, 4)`.
- The Master bus gain is applied **once** to the final sum. A voice routed directly
  to `Master` receives Master gain once (not squared).
- `setBusVolume` clamps to `[0, 4]`; negative/NaN becomes 0. `setBusMuted` flips
  gain to 0 but preserves the stored volume. Invalid `BusId` values are ignored;
  `busVolume(invalid)` returns 0 and `busMuted(invalid)` returns `true`.

### Voice volume and pan

- Voice volume is clamped to `[0, 4]`; pan is clamped to `[-1, 1]`.
- **Mono source — constant-power pan:** `angle = (pan + 1) * pi / 4`,
  `gainL = volume * cos(angle)`, `gainR = volume * sin(angle)`.
  Center gives `0.70710678 * volume` per channel (total power 1.0); hard left/right
  gives full `volume` on one channel and 0 on the other.
- **Stereo source — balance pan:** `pan > 0` attenuates left by `(1 - pan)`;
  `pan < 0` attenuates right by `(1 + pan)`; center is unity on both channels.

### Voices: one-shot and streaming

- `addOneShot(shared_ptr<const AudioClip>, VoiceParams)` plays an immutable
  interleaved float clip. At the mixer's own rate samples are copied bit-exactly.
- `addStreaming(shared_ptr<AudioStream>, VoiceParams)` pulls decoded frames through
  `AudioStream::readFrames()` into an internal lookahead FIFO. Partial reads are
  supported; returning 0 means EOF. `MemoryAudioStream` wraps an `AudioClip` and can
  cap frames per read to exercise chunk boundaries.
- **Looping:** one-shot loops wrap seamlessly with interpolation across the loop
  point. Streaming loops require `AudioStream::rewind()` to return `true`; at EOF
  the mixer rewinds and appends across the boundary. Non-seekable streams stop at
  the first EOF even if `loop=true`. `MemoryAudioStream::rewind()` succeeds and
  counts rewinds.
- **Sample-rate conversion:** sources may be mono or stereo at any positive sample
  rate. Linear interpolation is used with `step = sourceRate / mixerRate`; sources
  at the mixer rate take the exact-sample path. At EOF the final source frame is
  held until its duration elapses.
- **Lifecycle:** voices finish immediately after producing their final sample
  (`activeVoiceCount()` and `stats().voicesFinished` are updated within that render
  call). `stopVoice`/`stopAllVoices` release active slots. Handles are monotonically
  increasing and never reused. Capacity is 1..4096 active voices (default 64);
  `add*` returns `kInvalidVoiceHandle` when full or when given a null/malformed source
  or invalid bus. `setVoice*`/`stopVoice` return false for unknown/stopped handles.

### Output formats

- `renderFloat(float*, frames)` writes interleaved stereo float32, overwriting the
  buffer and clamping the final result to `[-1, 1]` (NaN becomes 0).
- `renderInt16(int16_t*, frames)` is bit-identical to
  `convertFloatToPcm16()` applied to `renderFloat()`. Quantization is symmetric:
  `int16 = lround(clamp(x, -1, 1) * 32767)` (range `[-32767, 32767]`);
  `pcm16ToFloat(v) = clamp(v / 32767, -1, 1)`.
- Rendering is independent of block splitting: any sequence of render chunk sizes
  produces the same samples as one whole-buffer render (tested with 1/7/13/64/127/88/100
  frame chunks), which is required for PS4 grain-sized callbacks.
- `Mixer` is single-threaded and not internally synchronized; callers must serialize
  control and render calls.

### Stats

`voicesStarted`, `voicesFinished`, `framesRendered` (stereo frames) and
`peakActiveVoices`.

## Host WAV I/O

`WavStreamWriter` writes RIFF/WAVE with placeholder sizes patched on `finish()`:

- **PCM16** (`SampleFormat::Int16`): `fmt ` chunk 16 bytes, format tag 1, no `fact`,
  44-byte header, 2 bytes/sample.
- **Float32** (`SampleFormat::Float32`): `fmt ` chunk 18 bytes (tag 3, cbSize 0) plus
  a 4-byte `fact` chunk, 58-byte header, 4 bytes/sample.
- Mono or stereo, any sample rate > 0; RIFF files up to 4 GiB (error above that).

`readWavFile()` parses RIFF/WAVE into normalized interleaved floats; supports PCM16
and IEEE float32, mono/stereo, plain or `WAVE_FORMAT_EXTENSIBLE` subformats, skips
unknown chunks, and rejects malformed/unsupported files with a descriptive error.

`WavFileBackend` implements `AudioBackend` for offline tests and reference renders:

```cpp
WavFileBackendConfig cfg{path, SampleFormat::Int16, AudioSpec{48000, 2}, 256};
WavFileBackend backend(cfg);
Mixer mixer;                       // set up buses/voices
backend.open(cfg.spec, renderCallback, &mixer, &err); // renderCallback calls mixer.renderFloat
backend.start();
backend.renderOffline(24000, &err); // pulls callback in blockFrames chunks
backend.stop();                     // patches header sizes and closes the file
backend.close();
```

`open()` validates the spec (48 kHz stereo default, matching `config.spec`), callback
and block size; `renderOffline()` requires `start()` and updates `callbacks`,
`framesRendered`, `framesOutput`, `errors`. `stop()`/`close()` are idempotent.

## Test coverage (`dg_audio_tests`)

1. `format_conversion` — clamps, NaN, rounding, PCM16 round-trip, null handling.
2. `wav_roundtrip` — byte-level PCM16/float32 header checks, file sizes, mono, empty,
   format mismatch, malformed/missing files.
3. `oneshot_center` — mono center pan gain, one-shot end timing, immediate finish,
   stats.
4. `pan_laws` — mono constant-power cases, stereo balance cases, live volume/pan
   clamping and invalid handles.
5. `loop_and_streaming` — clip loop on/off, streaming == one-shot with 3-frame
   partial reads, looping streaming rewind, non-seekable stream EOF stop.
6. `sample_rate_conversion` — 96 kHz -> 48 kHz (step 2), 24 kHz -> 48 kHz (step 0.5
   interpolation), streaming resample parity.
7. `bus_routing_and_gains` — per-bus sum, mute/unmute, gain clamping, master gain
   once, direct-to-Master routing, invalid bus safety.
8. `int16_and_clipping` — master clipping to +/-32767, partial sums, int16 render
   equals quantized float render.
9. `block_invariance` — whole-buffer vs split-chunk float/int16 bit equality.
10. `offline_wav_backend` — 24,000-frame 4-source 5-bus mix through `WavFileBackend`,
    comparison with whole-buffer int16/float render, analytic sample check at six
    frames, deterministic repeat file equality, float32 backend, error paths.
11. `voice_limits_and_lifecycle` — constructor/source validation, max voice limit,
    slot reuse with new handles, stopAll, silence, null/zero-frame renders.

## Cue manifest and controller (task g05)

`CueManifest` (`cue_manifest.hpp`/`.cpp`) loads
`data/audio/audio_cue_manifest.json` (schema `dgps4.audio_cue_manifest/v1`)
with a dependency-free strict JSON DOM parser and validates schema, numeric
ranges, category/bus values and referential integrity (unknown asset IDs,
non-SC nested cues, duplicate keys, trailing data, malformed JSON are
rejected with a descriptive error). `CueController`
(`cue_controller.hpp`/`.cpp`) bridges the manifest to `Mixer` through the
`CueAssetProvider` interface (`MemoryCueAssetProvider` is provided for host
tests and integration demos).

### Manifest contents

Generated deterministically by `tools/audio/build_cue_manifest.py` from b12's
`analysis/audio/audio_cues.json` (1,830,326 bytes, SHA-256
`33fe93edb902ff91a24e10769ab98b7c3647f544fbba6da206bdd681e9e226aa`, 906
table entries); the derived manifest contains no media:

- **890 playable wave assets**: 31 BGM, 6 ME, 144 SE, 709 Voice.
- **100 cues**: 5 SC SoundCues (2 BGM once-wrappers `SC_bgm010_Once` /
  `SC_bgm210_Once` and 3 SE variant groups: Count_Down 9 variants, Count_Up 9
  variants, Serach_FootStep 4 variants) and 95 CS EventScript mappings (2 me,
  18 se, 37 voice, 38 mixed). Six CS entries nest an SC SoundCue
  (`CS_EVENT_040_01`, `CS_EVENT_070_01`, `CS_EVENT_220_01`,
  `CS_EVENT_END08_00` -> Count_Up; `CS_EVENT_END02_00` -> bgm010_Once;
  `CS_EVENT_END10_00` -> bgm210_Once).
- **Mapping coverage**: 790/890 wave assets are reachable from at least one
  cue (88.76%): BGM 12/31, ME 6/6, SE 91/144, Voice 681/709. The remaining 100
  unmapped waves (19 bgm, 53 se, 28 voice) are listed in
  `unresolved.unmapped_waves`; they include `se/ExpGauge_Loop` and
  `se/SoulAura_Loop` (the only unmapped looping SE assets).
- **Unresolved / analysis notes**: 14 unreferenced asset entries
  (`unresolved.unreferenced_assets`), 4 waves without an embedded SoundClass
  (`se/Footstep_Bar_L/R`, `se/Footstep_Toilet_L/R` ->
  `unresolved.unresolved_sound_class`; resolved to SC_SE/SC_SFX by
  `SC_MainGame_Serach_FootStep`), 4 SE/Voice name collisions
  (`BATTLE_TRICK_PUKEYKISS_000/010/020/030`; bare names return
  `AssetAmbiguous`, category-qualified IDs play), 0 unresolved CS path/name
  refs, and 11 non-wave controls (4 sound_class, 1 sound_mix, 5
  voice_effect_preset, 1 attenuation; lookup-only, `NotPlayable`).
- **Mix defaults**: 48 kHz stereo; bus gains 1.0 for Master/BGM/SFX/Voice/UI;
  BGM fade-in 100 ms, crossfade 400 ms, 64-frame fade quantum; SE pool 16
  (max 24), 4 per cue; 2 voice slots; automatic `voice_active` rule ducks BGM
  to 0.398 (-8 dB) with 50 ms attack / 250 ms release, priority 30.
- `unresolved.pending_conversion`: all 890 waves await e03 conversion. Until
  the provider supplies PCM the controller reports `AssetUnavailable`
  (`stats().missingAssets`).

### Controller behavior

- **Lookup**: cue names take precedence over asset names. `SC_*` cues play;
  `CS_*` script packages and controls are `NotPlayable` (their mapping is
  available through `resolveCue()`/`findCue()`). Exact asset IDs and unique
  bare names (`bgm010`, `PutGlass`) play directly; colliding bare names return
  `AssetAmbiguous`.
- **BGM**: two streaming slots A/B, chosen explicitly or by `Auto` (first
  empty slot, otherwise alternating into the older slot). The previous track
  is faded out as the `outgoing` track of its own slot while the new track
  fades in on the other (or same, for explicit replacement). `crossfade=false`
  or `fadeOutMs=0` cuts the previous track immediately. `fadeInMs`/
  `fadeOutMs < 0` use manifest defaults; `LoopMode::Auto` follows the asset
  `loop` flag (`SC_*_Once` wrappers force once), `ForceLoop`/`Once` override.
  Pause/resume and immediate or fade-out stops are supported.
- **SE/ME**: one-shot pool shared by SE and ME (ME is routed to the SFX bus).
  Per-cue concurrency limit is keyed by SC cue name (so variants share a limit)
  or by asset ID for direct plays. When full, the lowest-priority resident is
  the steal victim (oldest among equal priorities); the incoming voice must
  have priority >= the victim or the call returns `PoolFull`.
- **Voice**: one sounding primary line plus one queued line (manifest
  `voice_slots` clamped to 1..2). A line arriving while both are occupied
  returns `VoiceBusy` and emits `VoiceRejected`. Natural completion promotes
  the queued line at the next quantum boundary (`VoiceFinished` then
  `VoiceStarted`); immediate `stopVoice`/`stopAllVoices` promote synchronously.
  Timed `stopVoice(id, fadeMs)` fades and promotes when the fade completes.
- **Ducking**: envelopes step on the 64-frame quantum grid. The manifest
  `voice_active` rule is automatic and active while the primary voice sounds
  (including during its timed fade-out stop). `PlayOptions::duckGain > 0`
  overrides that rule's gain for the primary line (clamped [0, 1]; 1.0 disables
  the audible duck). `setDuckTrigger` creates or updates manual triggers on any
  mixer bus; the strongest (minimum) gain wins, ties break by higher priority
  then lexicographically smaller id; attack time is used when ducking deeper,
  release time when recovering.
- **Mixing**: `setBusGain` sets base gains (clamped [0, 4]) and pushes
  `base * duckFactor` to the mixer bus; Master gain applies once to the summed
  mix. Mono sources use constant-power pan, stereo sources use balance pan.
  `renderInt16` is bit-identical to `convertFloatToPcm16` over `renderFloat`.
- **Rendering/events**: `renderFloat`/`renderInt16` split caller blocks on the
  quantum grid; fades, ducking, state transitions and `CueEvent`s update at
  boundaries and depend only on the absolute frame clock. `renderCallback`
  adapts the controller to `AudioBackend` / `WavFileBackend`.

### Cue tests (`dg_audio_cue_tests`)

17 tests / 6,351 checks using synthetic PCM clips only: manifest
load/summary/coverage, SC/CS mapping, lookup/resolution, SC variant selection,
BGM fades/slots/crossfade/loop/once/stops, block-split invariance and int16,
render callback + WAV backend, SE lifecycle/stops/steal, Voice
queue/promotion, automatic duck attack/release on fade-out stop, per-cue
`duckGain` overrides, manual duck triggers and tie-breaks, bus gains/pan/
clipping/sine exactness, name helpers/provider utilities, and a minimal
manifest plus JSON/schema/integrity rejection cases.

## PS4 audio runtime (task s11)

`dg::audio::Ps4AudioRuntime` (`include/dg/audio/ps4_audio_runtime.hpp`,
`ps4_audio_out_backend/ps4_audio_runtime.cpp`) is the production PS4 output path
built on the s02 backend. Full API, threading/lifetime rules, telemetry and
console verification steps are in
[`docs/audio/ps4_audio_runtime.md`](../../docs/audio/ps4_audio_runtime.md);
highlights:

- **Dedicated audio thread:** forces `useAudioThread=true`; on PS4 the thread
  blocks in `sceAudioOutOutput(handle, block)` (one `nullptr` drain after join on
  `stop()`). On host the same loop runs against the blocking `FakePs4AudioOutDevice`
  (CV wait while the device ring is full, woken by `consumeFrames()` or
  `stop()`); `hostBlockingOutput=false` exercises the BUSY/overrun path. The s02
  default `useAudioThread=false` keeps `pumpBlock()` determinism for its tests.
- **Sources:** `openWithMixer(spec, Mixer*)`, `openWithController(spec,
  CueController*)`, or `openWithCallback(spec, fn, user)` for a future r20
  audio-service render callback. All require `negotiatePs4AudioOutput(spec)` to
  be `Exact` (48000 Hz stereo); mono/other rates report `ConversionRequired`,
  malformed specs `Unsupported`. Mixer/CueController must be 48 kHz.
- **Command transfer:** lock-free SPSC `Ps4AudioCommandRing` (256 entries;
  `SetBusGain`, `SetBusMuted`, `StopAllVoices`, `Pause`, `Resume`, `Seek`),
  drained at block start on the audio thread; invalid/full enqueues increment
  `commandsDropped`. `CueController::setBusMuted/busMuted` was added so
  `SetBusMuted` preserves stored gain/duck envelopes.
- **Volume/mute:** software output gain (clamped `[0,4]`, finite) and atomic mute
  applied after rendering (mute emits exact zero while source/clock keep
  advancing), plus `setVolume(left, right)` delegating to hardware
  `sceAudioOutSetVolume`. Pause emits silence blocks and freezes source/clock.
- **Telemetry:** `Ps4AudioTelemetry` snapshots state, volumes, callbacks,
  paused/rendered/submitted blocks/frames, device errors, drain, host-mock
  underrun/overrun counters (0 on PS4; not exposed by `AudioOut.h`), command
  queue counters and clock mirror.
- **A/V clock:** seqlock snapshot `clockState()` (`mediaFrames`, `baseSeconds`
  from queued `Seek`, `mediaTimeSeconds`, `submittedFrames`, `playing`), plus
  `setClockObserver()` invoked once per non-paused block on the audio thread to
  bridge into `dg::avsync::AudioMasterClock::onSamplesRendered(frames)`.
- **Verified:** host mock suite `dg_ps4_audio_runtime_tests` (10 suites / 5,730
  checks, 0 failures; g++ 14.2.0, Clang 20.1.8, MSVC 19.44.35230; CTest 4/4),
  and PS4 cross-compile via OpenOrbis v0.5.4 CMake `Orbis` toolchain + manual
  `ld.lld` PIE link importing only the six s02 `sce*` symbols. Not yet run on
  PS4 hardware; blocking cadence, drain, volume concurrency, underrun visibility
  and suspend/resume remain for console verification.
- **r20 handoff:** r20 was still open/absent during s11; it should own one
  runtime and use `openWithController` or `openWithCallback` (bus/stop commands
  ignored in callback mode - r20 owns its state; pause/resume/seek, gain/mute,
  clock, telemetry and hardware volume still apply). This is implemented by
  `dg::audio::AudioService` (task r20, below).

## Runtime audio service (task r20)

`dg::audio::AudioService` (`include/dg/audio/audio_service.hpp`,
`src/audio_service.cpp`) is the game-facing audio front end. It owns one g05
`CueController` + d06 `Mixer`, resolves cues/assets through an
`AssetRegistryCueAssetProvider` backed by `dg::assets::AssetRegistry` and the
committed `data/audio/audio_catalog.json` (890 entries: 73 chunked streams, 817
ondemand; schema `dgps4.audio_catalog/v1`, SHA-256
`847cc4799802ce16db272529de4e3683f1c8ba7503a86c3f9d71032f5dbc4a92`).

- **Catalog:** `AudioCatalog` (`audio_catalog.{hpp,cpp}`) parses/validates the
  catalog and cross-checks every entry against the g05 manifest in both
  directions at `init` (`unexplainedMissing == 0`). Regenerate/verify with
  `python tools\audio\build_audio_catalog.py` / `--check`.
- **Provider:** `AssetRegistryCueAssetProvider` decodes `pcm_s16le` clips with a
  bounded LRU cache (128 clips / 64 MiB by default), opens rewindable chunked
  streams for stream assets, and classifies every failure (`catalogMisses`,
  `registryMisses`, `metadataMismatches`, `unsupportedFormats`, `decodeErrors`,
  `streamChunkErrors`; `unexplainedMissing` stays 0). `AssetRegistry` gained
  `stream_chunk_into()` for allocation-free chunk copies on the stream path.
- **Threading:** control-thread requests (`playAsset`/`playBgm`/`playSe`/
  `playVoice`, `stop*`, `setMasterVolume`, `setBusGain`/`setBusMuted`,
  `setSoundClassGain`/`Muted`, duck-trigger controls) push fixed-size commands
  into a 256-entry lock-free SPSC ring and return a request ID; the audio thread
  drains them inside `render(float*, frames)` / `renderInt16` /
  `renderCallback` (`Ps4AudioRuntime::openWithCallback` adapter), then publishes
  stats and pushes results (256) and events (512) back to the control thread.
  Request/result/event drops are counted, never blocking.
- **Mixing:** BGM stream slots/crossfade/pause, SE pool/priority/steal/per-cue
  limits, voice queue/promotion, automatic and manual ducking, bus gains/mutes,
  SoundClass routing, master volume post-mix clamp, 44.1 kHz resampling,
  sample-accurate clip ends and graceful `AssetUnavailable` behavior.
- **Tests and docs:** `dg_audio_service_tests` (12 suites, 3,265 checks, 0
  failures; synthetic fixture generated into the build dir only) plus full API,
  mixing verification, PS4 thread integration contract, performance budget and
  limitations in
  [`docs/audio/audio_service.md`](../../docs/audio/audio_service.md).

## Not included / limitations

- No audio decoder (Vorbis/Opus/ADPCM/etc.) is bundled. Streams supply decoded PCM;
  game asset decoding belongs to the asset-pipeline tasks (`a10`/`e03`).
- Maximum two source channels; no surround, pitch-shift, filters, reverb, or
  per-bus pan. Linear interpolation only (no sinc resampler).
- Mixer control calls are not lock-free; for the PS4 realtime thread, control writes
  must be queued to the audio thread (see PS4 runtime/backend docs).
- `Ps4AudioOutBackend` and `Ps4AudioRuntime` are compiled and host-tested against
  the deterministic fake, and their `__ORBIS__` paths were cross-compiled/linked
  against OpenOrbis v0.5.4 headers and stub libraries. Neither has been run on PS4
  hardware; blocking behavior of `sceAudioOutOutput`, drain, volume, thread
  scheduling and block timing remain to be verified on console (see
  `docs/audio/ps4_audio_runtime.md` and `docs/audio/ps4_audio_out_backend.md`).

## License / provenance

All code in this directory is original clean-room work for this repository. No
third-party source, binaries, decoders, or original game assets are included.
