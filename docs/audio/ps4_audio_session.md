# PS4 audio session: AudioService + audio output + A/V clock (task p26)

## Overview and status

`dg::audio::Ps4AudioSession` (`src/audio_session/include/dg/audio/ps4_audio_session.hpp`,
`src/audio_session/src/ps4_audio_session.cpp`) is the wave-5 glue layer that wires
the real audio data path into the PS4 AudioOut runtime:

```
AssetRegistry (mounted dgpack packs: audio/audio_se/audio_bgm/audio_voice)
  -> AudioService (g05 CueManifest + x02 AudioCatalog + AssetRegistry provider
     -> CueController -> Mixer, 48 kHz stereo float mix)
  -> Ps4AudioRuntime audio thread (openWithCallback(&AudioService::renderCallback))
     -> PS4: real OpenOrbis sceAudioOut 48 kHz S16 stereo blocking output
     -> host: blocking FakePs4AudioOutDevice (same block loop)
  + AudioMasterClock fed by the runtime clock observer + VideoAudioClockBridge
  + cue-table driver, mixing controls, transport, and device_run markers
```

Confirmed in this workspace (Windows host, **not executed on PS4 hardware**):

- Host tests `dg_audio_session_tests`: **531 checks / 0 failures** across 6 suites
  (`markers` 16, `lifecycle` 106, `cue_expansion_and_sequence` 128,
  `real_manifest` 51, `device_path` 109, `transport_clock` 121), MinGW g++ 14.2.0.
- `ctest -R "audio_session|audio_smoke"`: 3/3 pass (`dg_audio_session_tests`,
  `dg_audio_smoke_fixture`, `dg_audio_smoke_fixture_offline`).
- `dg_audio_smoke --bundle-dir <uniform720>` with the real released audio packs
  (host fake device and `--offline`) plays real cues/assets: **10 results ok /
  0 failed, peak 21213 (device) / 0.647381 (offline)**, all 32 captured device
  blocks non-silent, `deviceErrors=0`, `open=true running=true sampleRate=48000
  channels=2`, and `cleanup: RESULT PASS audio_closed=1 audio_stopped=1`.
- `scripts/ps4/device/device_run.py evaluate` over that device log reports the
  `audio` subsystem as `pass` with evidence tokens `open=true`, `running=true`,
  `sampleRate=48000`, `channels=2`, `deviceErrors=0`.
- Existing related host tests still pass: `dg_audio_tests`,
  `dg_ps4_audio_out_tests`, `dg_ps4_audio_runtime_tests`, `dg_audio_cue_tests`,
  `dg_audio_service_tests` (3265 checks), `dg_avsync_tests`.

PS4 console execution (real `sceAudioOut*` call cadence/blocking, drain on stop,
hardware volume, suspend/resume, PS4 cross-compilation and ELF/PKG packaging) is
**console-PENDING**; see [Console-PENDING checks](#console-pending-checks).

## Files

| Path | Purpose |
| --- | --- |
| `src/audio_session/include/dg/audio/ps4_audio_session.hpp` | Public API: cue expansion/sequence structs, `Ps4AudioSessionConfig`, `AudioDeviceMarker` + formatter functions, `Ps4AudioSession` |
| `src/audio_session/src/ps4_audio_session.cpp` | Session implementation: lifecycle, mixing wrappers, cue expansion/driver, offline render, clock observer/transport, marker formatting |
| `src/audio_session/smoke/audio_smoke.cpp` | `dg_audio_smoke` cue-sequence smoke (fixture or real bundle; host fake device / PS4 AudioOut / `--offline`) |
| `src/audio_session/tests/test_audio_session.cpp` | Host-only test suite (`dg_audio_session_tests`) |
| `src/audio_session/CMakeLists.txt` | Targets `dg_audio_session`, `dg_audio_smoke`, host-only `dg_audio_session_tests`, fixture generation and CTest entries |
| `CMakeLists.txt` | Adds `src/audio_session`, requires `dg_audio_session`/`dg_audio_smoke` (+ host tests) |

## Public API

### Lifecycle

```cpp
Ps4AudioSession session(Ps4AudioSessionConfig{...});
session.init(&err);   // mounts an owned registry if config.registry == null; AudioService::init
session.open(&err);   // Ps4AudioRuntime::openWithCallback(48 kHz stereo, AudioService::renderCallback) + clock observer
session.start(&err);  // starts the runtime audio thread; clock_.play() unless startPaused
session.stop();       // stops audio thread, pauses clock
session.close();      // stops + closes runtime, pauses clock, marks audio unavailable
session.shutdown();   // close + AudioService::shutdown + release owned registry
```

- Borrowed registry (`config.registry != nullptr`) must be mounted and outlive
  the session; owned registry uses `mount_options` (`asset_root`,
  `degrade_on_pack_failure`, `verify_pack_sha256`, ...).
- Manifest/catalog come from paths (`cue_manifest_path`, `cue_catalog_path`) or
  inline JSON; inline wins, matching `AudioService::init`.
- `AudioService` counters (`playRequests`, `playOk`, ...) are cumulative for the
  service lifetime and survive runtime `stop`/`close`/`open`; `shutdown()` +
  `init()` creates a fresh service. Runtime telemetry resets on each `open()`.

### Playback and mixing controls

All request methods enqueue onto the AudioService command ring; the audio thread
drains and applies them at block start in `AudioService::render`.

- `playAsset/playBgm/playSe/playVoice(cueOrAsset, PlayOptions)`
- `stopBgm/stopAllBgm/setBgmPaused/stopSe/stopAllSe/stopVoice/stopAllVoices/stopAll`
- `setMasterVolume(float)` — post-mix master gain owned by AudioService
  (runtime `outputGain` stays 1.0); `setMuted(bool)` — immediate exact-zero
  runtime mute that keeps mixing/counters advancing
- `setBusGain(BusId, gain)`, `setBusMuted(BusId, muted)` (BGM/SFX/UI/Voice/Master)
- `setSoundClassGain(name, gain)`, `setSoundClassMuted(name, muted)`
  (`"SC_BGM"` -> BGM bus, etc.)
- `setDuckTrigger(id, bus, gain, priority, attackMs, releaseMs)`,
  `setDuckTriggerActive(id, active)`, `clearDuckTrigger(id)`,
  `clearAllDuckTriggers()`; manifest `mix.ducking` rules (e.g. automatic
  `voice_active` -> BGM 0.5 while a primary voice is active) are enforced by
  `CueController` and reject manual activation.

### Cue-table wiring

`expandCue(name)` returns deduplicated assets in manifest order using
`CueManifest`:

- `SC_*` SoundCue: variants, channel derived from cue category; marked
  `delegated_to_controller` (variant selection stays in `CueController`).
- `CS_*` EventScript package: direct refs in order bgm -> se -> me -> voice, then
  variants of nested `SC_*` cues; nested names/missing refs are reported.
  `CueController` treats `CS_*` as `NotPlayable`, so the session submits the
  expanded assets through `playBgm`/`playSe`/`playVoice` (me routed as SE).

`playCue(name, CuePlayOptions)` / `playCues(vector<string>, options)` return
`CueStepReport` / `CueSequenceReport` (candidates, planned, requested, rejected,
per-channel counts `by_channel[1..4]`, request ids):

- `SC_*`: one request; `CueController` selects variant (`play.variantIndex` or
  non-repeating random) or the cue is a single variant.
- `CS_*`: bounded selection — `cs_max_assets_per_channel` (default **1 = first
  candidate per channel in manifest order**, 0 = none, `SIZE_MAX` = all), or
  explicit `cs_select_assets` (must belong to the expansion; unknown ids are
  rejected; duplicates ignored). Applied `PlayOptions` (fade, loop, volume,
  pan, priority, ...) are forwarded to every request.
- Synthetic fixture check: `CS_Battle_Lose` expands to 1 bgm + 1 se + 1 me + 7
  voice = 10 candidates; default policy plans/requests 1 per channel (6 total
  including SC cues), reporting `by_channel = [_,2,2,1,1]`.
- Real manifest coverage (`data/audio/audio_cue_manifest.json` /
  `audio_catalog.json`): 100 cues (5 SC + 95 CS), 890 assets; the expansion test
  checks nested CS SoundCues and category->channel mapping.

**Not yet recovered / not claimed:** the per-script EventScript timing and
selection table (p13/p56 cue map). This layer only performs manifest-order
selection and never claims to reproduce script timing; when the recovered table
is available the same `playBgm`/`playSe`/`playVoice` primitives can be driven
from it.

### A/V sync transport and clock

- The runtime observer trampoline receives `(sampleRate, framesThisBlock)` on the
  audio thread; only 48 kHz blocks are forwarded to
  `AudioMasterClock::onSamplesRendered` (atomics only, no rate conversion).
- `updateClock()` advances `AudioMasterClock` from the control/presentation
  thread and returns its snapshot; `masterClock()` exposes the clock,
  `videoClockBridge()` / `videoClock()` expose `VideoAudioClockBridge`
  (`dg::video::AudioClock` contract).
- `setPaused(bool, &err)` enqueues runtime Pause/Resume, waits until
  `runtimeClockState().playing` flips, and pauses/resumes the master clock so no
  samples are counted while paused; resuming restarts the clock before the audio
  thread renders the first resumed block.
- `seek(seconds, &err)` requires finite `>= 0`; while playing it quiesces the
  audio thread with a pause, resets the master clock epoch (`clock_.seek`) and
  enqueues the runtime seek, waits for `telemetry.seeks` to advance, then
  resumes. The runtime `pauses`/`resumes` counters include these seek quiesce
  pairs (e.g. two seeks while playing + an explicit pause/resume seen in the
  transport suite yields `seeks=2 pauses=3 resumes=3`).
- `renderOffline(float*, frames)` renders on the calling thread with no device
  when the runtime is not running; valid after `init()` for offline mixing tests.

### Offline vs device rendering

- Device path (PS4 or host): `open()` + `start()` run the dedicated runtime
  thread; host builds use the blocking `FakePs4AudioOutDevice`
  (`deviceQueueBlocks=4`) and control-thread waits/`waitForRenderedFrames` pump
  queued blocks so the audio thread can proceed. Commands are applied at block
  start, so tests that check exact output levels discard stale queued blocks
  (up to 4 queued + 1 in-flight) before capturing the fresh-state block.
- Offline path: `renderOffline()` calls `AudioService::render` directly on the
  caller thread (commands processed at each call).

## device_run evidence markers

`formatAudioDeviceMarker(marker)` emits one line starting with the canonical
tokens consumed by `scripts/ps4/device/device_run.py`:

```
audio: open=true running=true sampleRate=48000 channels=2 deviceErrors=0 \
  blockFrames=1024 deviceHandle=1 ... outputGain=1.0000 callbacks=... \
  framesRendered=... framesSubmitted=... underrunEvents=0 ... playRequests=... \
  playOk=... playFailures=0 ... masterVolume=1.0000 muted=false \
  clockMaster=audio-samples clockSeconds=... clockAudioSeconds=... \
  clockLocked=true cues=100 scCues=5 csCues=95 assets=890
```

- `audioDeviceMarkerPassed()` requires `open && running &&
  sampleRate==48000 && channels==2 && deviceErrors==0` (equivalent to the
  device_run.py tokens plus the `audio: RESULT FAIL` / non-zero `deviceErrors`
  failure rule).
- `formatAudioFailureMarker(reason)` emits `audio: RESULT FAIL reason=<token>`
  (`sanitizeToken` keeps `[A-Za-z0-9._-]`, maps everything else to `_`).
- `formatAudioCleanupMarker(closed, detail)` emits
  `cleanup: RESULT PASS audio_closed=1 audio_stopped=1 detail=<token>` or
  `cleanup: RESULT FAIL audio_closed=0 detail=...`.
- The `--offline` smoke mode deliberately never emits `audio:`/`cleanup:`
  device markers so it cannot satisfy console device gates.

Reference host marker line (real bundle smoke, host fake device):

```
audio: open=true running=true sampleRate=48000 channels=2 deviceErrors=0 blockFrames=1024 deviceHandle=1 lastDeviceError=0 outputGain=1.0000 callbacks=32 pausedBlocks=0 framesRendered=32768 framesSubmitted=32768 underrunEvents=0 overrunEvents=0 commandsEnqueued=0 commandsApplied=0 commandsDropped=0 seeks=0 pauses=0 resumes=0 playRequests=10 playOk=10 playFailures=0 activeBgm=1 activeSe=5 activeVoice=2 masterVolume=1.0000 muted=false clockMaster=audio-samples clockSeconds=0.682667 clockAudioSeconds=0.682667 clockLocked=true cues=100 scCues=5 csCues=95 assets=890
cleanup: RESULT PASS audio_closed=1 audio_stopped=1 detail=device_mode
```

## Smoke artifact and commands

`dg_audio_smoke` plays a fixed cue sequence through `Ps4AudioSession`:

- Fixture sequence: `SC_ClickButton`, `SC_LoopBgm`, `SC_ClickVariants`,
  `SC_Me`, `CS_MixedEvent`.
- Real bundle sequence: `SC_MainGame_Board_Count_Down`,
  `SC_MainGame_Serach_FootStep`, `CS_Trick_MadnessBell`, `SC_bgm010_Once`,
  `CS_Battle_Draw`, `CS_Battle_Lose`.

Host build and run (from repo root; prebuilt tree `C:\dgps4-a55\build\host`):

```powershell
cmake --build C:\dgps4-a55\build\host --target dg_audio_smoke dg_audio_session_tests
& C:\dgps4-a55\build\host\bin\dg_audio_session_tests.exe `
    --fixture-dir C:\dgps4-a55\build\host\src\audio_session\audio_service_fixture

# Synthetic fixture smoke (device mode, emits markers)
& C:\dgps4-a55\build\host\bin\dg_audio_smoke.exe `
    --fixture-dir C:\dgps4-a55\build\host\src\audio_session\audio_service_fixture `
    --blocks 32

# Real uniform720 audio packs (host fake device + offline)
& C:\dgps4-a55\build\host\bin\dg_audio_smoke.exe `
    --bundle-dir C:\dgps4-cache\bundle-uniform720-v1 --blocks 32
& C:\dgps4-a55\build\host\bin\dg_audio_smoke.exe `
    --bundle-dir C:\dgps4-cache\bundle-uniform720-v1 --offline --blocks 64

ctest --test-dir C:\dgps4-a55\build\host -R "audio_session|audio_smoke" --output-on-failure
```

- `--bundle-dir DIR` mounts `DIR` as asset root, enables
  `degrade_on_pack_failure` + `verify_pack_sha256`, and uses the real manifest
  and catalog. For audio-only smoke only `manifest.json` plus
  `packs/audio.dgpack`, `packs/audio_se.dgpack`, `packs/audio_bgm.dgpack` and
  `packs/audio_voice.dgpack` are required from `bundle-uniform720-v1`; missing
  non-audio packs degrade. Packs stay in `C:\dgps4-cache`, never in git.
- `--blocks N` (default 32 device / 64 offline), `--block-frames N` (256..2048
  step 256, default 1024), `--log-file PATH` (tee lines to file).

Recorded evidence logs committed with the task report:

- `reports/tasks/p26_smoke_fixture.txt`
- `reports/tasks/p26_smoke_bundle_device.txt`
- `reports/tasks/p26_smoke_bundle_offline.txt`

## Console-PENDING checks

Host verification covers the full AudioService -> CueController -> Mixer ->
Ps4AudioRuntime callback loop, mixing math, marker contract, clock bridge, and
real-asset decoding/mixing with the host fake device. The following require a
PS4 (or PS4 CI run) and are not claimed as verified:

1. **Cross-compile** `dg_audio_session` and `dg_audio_smoke` (`__ORBIS__`) with
   the OpenOrbis v0.5.4 toolchain, and link the PS4 ELF/OELF/PKG (p64's
   `dg_ps4_audio_smoke` covers the lower-level runtime path; link
   `dg_audio_session` for the session-backed smoke).
2. **Real `sceAudioOut` open/thread**: `sceAudioOutInit`, `sceAudioOutOpen`
   (48 kHz, S16 stereo, 256..2048 grains), blocking `sceAudioOutOutput`
   cadence, and drain with `sceAudioOutOutput(handle, nullptr)` on stop.
3. **On-console markers**: run `dg_audio_smoke` on hardware, capture the device
   output log, and confirm `device_run.py evaluate` reports `audio: pass` with
   `deviceErrors=0` and no `audio: RESULT FAIL`.
4. **Hardware volume/mute and suspend/resume**: `sceAudioOutSetVolume` mapping
   vs software mute; behavior across suspend/resume and device errors
   (`lastDeviceError`, `deviceErrors`).
5. **Real bundle packaging on PS4**: install the uniform720 packs at the
   `/app0` asset root used by the PS4 package and play the real cue sequence on
   console; confirm non-silent output and A/V clock lock
   (`clockMaster=audio-samples`, `clockLocked=true`).
6. **EventScript cue timing**: bind the recovered p13/p56 cue/trigger table
   (script timing, BGM slot/fade parameters, video-sync cues) to the cue driver
   once it lands; current CS handling is manifest-order bounded selection only.

## Related docs and tasks

- `docs/audio/audio_service.md` — r20 AudioService, CueManifest, CueController,
  AudioCatalog, AssetRegistry audio provider.
- `docs/audio/ps4_audio_runtime.md` — s11 runtime thread, command ring, clock
  pump, telemetry, clock state.
- `docs/audio/ps4_audio_out_backend.md` — s02 backend and OpenOrbis AudioOut
  contract/fake device.
- `docs/audio/av_inventory.md` — p56 AV asset inventory and cue map.
- `src/audio_smoke/` — p64 self-contained PS4 AudioOut smoke ELF/OELF/PKG and CI
  job (lower-level `Ps4AudioRuntime`/`CueController` path).
- p25 video clock/VideoOut and p13/p56 cue recovery are the adjacent inputs for
  full A/V synchronization and script-timed cue playback.
