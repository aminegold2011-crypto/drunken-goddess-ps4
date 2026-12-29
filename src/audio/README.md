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
    ps4_audio_out_backend.hpp  Ps4AudioOutBackend, config, host S16 ring/fake device
  ps4_audio_out_backend/
    ps4_audio_out.cpp        backend lifecycle + OpenOrbis sceAudioOut calls under __ORBIS__
    ps4_audio_out_fake.cpp   host-only ring buffer and FakePs4AudioOutDevice
  src/
    audio_types.cpp, audio_clip.cpp, audio_stream.cpp, mixer.cpp,
    wav_io.cpp, wav_backend.cpp
  tests/test_audio.cpp         self-contained host test suite (11 tests, 147,751 checks)
  tests/test_ps4_audio_out.cpp host PS4 AudioOut backend tests (10 tests, 26,867 checks)
```

CMake targets: static library `dg_audio` (alias `dg::audio`), and when
`DG_AUDIO_BUILD_TESTS=ON` (default) executables `dg_audio_tests` and (host builds
only) `dg_ps4_audio_out_tests`, both registered with CTest. On PS4/Orbis builds
(`CMAKE_SYSTEM_NAME=Orbis`, `DG_TARGET_PS4`, or `DG_AUDIO_ENABLE_PS4=ON`) the
target compiles the real `__ORBIS__` device path, defines `__ORBIS__=1` and
`_DEFAULT_SOURCE=1` publicly, skips the host fake/tests, and links
`SceAudioOut`/`SceUserService` (set `OPENORBIS_INCLUDE_DIR`/`OPENORBIS_LIB_DIR`).
See [`docs/audio/ps4_audio_out_backend.md`](../../docs/audio/ps4_audio_out_backend.md)
for exact OpenOrbis header citations, commands and hardware-unknown items.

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

The test executable accepts `--out-dir <dir>` (default `test_output`) and writes
the generated WAV files there. `dg_ps4_audio_out_tests` needs no arguments and
runs the deterministic PS4 fake backend suite (10 tests / 26,867 checks; default
block 1024 frames S16 stereo, 256..2048 step 256 allowed). Build outputs (`build/`)
and `.wav` files are git-ignored and must never be committed.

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

## Not included / limitations

- No audio decoder (Vorbis/Opus/ADPCM/etc.) is bundled. Streams supply decoded PCM;
  game asset decoding belongs to the asset-pipeline tasks (`a10`/`e03`).
- Maximum two source channels; no surround, pitch-shift, filters, reverb, or
  per-bus pan. Linear interpolation only (no sinc resampler).
- Mixer control calls are not lock-free; for the PS4 realtime thread, control writes
  must be queued to the audio thread (see PS4 backend doc).
- `Ps4AudioOutBackend` is compiled and host-tested against the deterministic fake,
  and its `__ORBIS__` path was cross-compiled/linked against OpenOrbis v0.5.4
  headers and stub libraries. It has not been run on PS4 hardware; blocking
  behavior of `sceAudioOutOutput`, drain, volume and 1024-frame block timing remain
  to be verified on console (see `docs/audio/ps4_audio_out_backend.md`).

## License / provenance

All code in this directory is original clean-room work for this repository. No
third-party source, binaries, decoders, or original game assets are included.
