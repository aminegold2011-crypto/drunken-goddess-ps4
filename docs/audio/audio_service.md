# Runtime audio service - cue controller, mixer, asset provider and PS4 AudioOut bridge (task r20)

## Overview and status

`dg::audio::AudioService` (`src/audio/include/dg/audio/audio_service.hpp`,
`src/audio/src/audio_service.cpp`) is the runtime audio front end that wires the
existing pieces together:

- **x02 converted audio metadata** -> `data/audio/audio_catalog.json` (schema
  `dgps4.audio_catalog/v1`, 890 entries, pure metadata, no audio bytes).
- **x12 AssetRegistry** -> `dg::audio::AssetRegistryCueAssetProvider`
  (`src/audio/src/asset_registry_audio_provider.cpp`), a `CueAssetProvider`
  that decodes `pcm_s16le` clips and opens chunked PCM streams from mounted
  asset packs.
- **g05 `CueController`** + **d06 `Mixer`** (unchanged APIs, one controller and
  one mixer owned per service) for BGM slots/crossfades, SE pool/priority,
  voice queue/ducking, buses, master volume, SoundClass routing and events.
- **Lock-free game-thread command ring** and audio-thread result/event rings,
  so game code never touches `Mixer`/`CueController` while the audio thread is
  rendering.
- **Float stereo render entry points** (`render`, `renderInt16`,
  `renderCallback`) matching `AudioRenderCallback` for
  `Ps4AudioRuntime::openWithCallback(AudioSpec{48000, 2}, ...)`
  (s02/s11 output path).

Confirmed in this workspace (Windows host, **not executed on PS4 hardware**):

- Catalog check: `python tools\audio\build_audio_catalog.py --check` ->
  `AUDIO_CATALOG_OK entries=890 stream=73 ondemand=817 sha256=847cc479...`
- Host offline-render tests: `dg_audio_service_tests` 12 suites / **3,265
  checks, 0 failures** (MinGW g++ 14.2.0, Debug); repeated 5x with identical
  results. `ctest` audio targets 5/5 pass (`dg_audio_tests`,
  `dg_ps4_audio_out_tests`, `dg_ps4_audio_runtime_tests`,
  `dg_audio_cue_tests`, `dg_audio_service_tests`).
- Real-metadata resolution: 890/890 catalog entries validated against the 890
  manifest assets in both directions at `AudioService::init`, and the real
  100-cue manifest (95 `CS_*`, 5 `SC_*`, 790 mapped assets) loads cleanly.
  `unexplainedMissing == 0` for every missing/unsupported fixture case
  (classified as `catalogMisses`, `registryMisses`, `metadataMismatches` or
  `unsupportedFormats`).
- Host performance measured from a Release build (see
  [Performance budget and measurements](#performance-budget-and-measurements)).

Not yet verified: PS4 hardware behavior, PS4 cross-compile of the r20 target,
and in-engine integration into the game frame loop. See
[Known limitations and next steps](#known-limitations-and-next-steps).

## Files

| Path | Purpose |
| --- | --- |
| `data/audio/audio_catalog.json` | Derived x02/g05 join: 890 assets with registry path, category/bus, priority, PCM metadata, stream/loop flags (532,255 bytes) |
| `tools/audio/build_audio_catalog.py` | Deterministic catalog generator and `--check` verifier |
| `src/audio/include/dg/audio/audio_catalog.hpp`, `src/audio/src/audio_catalog.cpp` | `AudioCatalog` parser, invariants and manifest coverage validation |
| `src/audio/include/dg/audio/asset_registry_audio_provider.hpp`, `src/audio/src/asset_registry_audio_provider.cpp` | `CueAssetProvider` over AssetRegistry with LRU clip cache, chunked streams and classified missing-asset stats |
| `src/audio/include/dg/audio/audio_service.hpp`, `src/audio/src/audio_service.cpp` | `AudioService` public API, command/result/event rings, render pipeline, stats |
| `src/audio/tests/test_audio_service.cpp` | 12 host offline-render test suites (real data, catalog, provider, lifecycle, rings, BGM, SE, voice/ducking, mixer controls, preload/adapters, PS4 runtime bridge, threaded SPSC) |
| `tests/audio/make_audio_service_fixture.py` | Builds the synthetic fixture (pack, registry manifest, cue manifest, catalog) in the build directory only |
| `src/assets/asset_registry.{h,cpp}` | Added `stream_chunk_into()` (copy a stream chunk into a caller-provided buffer, no temporary vector); `stream_chunk()` now shares the same validated locator and statistics behavior |
| `src/audio/CMakeLists.txt`, top-level `CMakeLists.txt` | `dg_audio_service` library + `dg_audio_service_tests` target/CTest entry, fixture generation |

## Architecture and data flow

```text
game/control thread                       audio thread (Ps4AudioRuntime or offline test)
---------------------                     ----------------------------------------------
AudioService::playSe("SC_ClickButton")    Ps4AudioRuntime::renderBlock()
  -> fixed AudioServiceCommand (256 ring)   -> AudioService::renderCallback()
  -> returns AudioRequestId                   -> AudioService::render(out, frames)
AudioService::pollResult() / pollEvent()       1. drain command ring
  <- result ring (256) / event ring (512)      2. CueController command (resolve cue/asset,
                                                BGM crossfade, SE pool, voice queue, ducking)
                                               3. CueController::renderFloat (= Mixer)
                                               4. apply master volume post-mix, clamp
                                               5. publish atomic stats, drain events
```

- **Metadata**: `AudioService::init` loads the g05 cue manifest (path or inline
  JSON, 125,487 bytes committed) and the r20 catalog (path or inline JSON,
  532,255 bytes committed), then calls `AudioCatalog::validateAgainstManifest`.
  Any missing/extra asset or category/bus/loop/registry-path disagreement
  fails init with `audio service: catalog/manifest coverage: ...`.
- **Provider**: `AssetRegistryCueAssetProvider` resolves the asset ID through
  the catalog to `audio/<lowercase asset id>` in the mounted registry.
  `loadClip` decodes ondemand assets via `AssetRegistry::load_audio` and
  stream-resident assets via `stream_chunk_into` (CueController voices use
  `loadClip` even for the 42 stream voice assets). `openStream` returns a
  rewindable chunked PCM stream for stream assets and a memory stream over the
  cached clip for ondemand assets. Non-48 kHz clips are returned at their source
  rate; `Mixer` resamples to 48 kHz.
- **Cache**: decoded clips are kept in an LRU bounded by
  `providerOptions.maxCachedClips` (default 128) and
  `providerOptions.maxCachedClipBytes` (default 64 MiB); either 0 disables
  caching. `openStream()` on a stream entry (the BGM playback path) never
  caches the whole clip; each call returns a new chunked stream. In contrast,
  `loadClip()`/`preloadAsset()`/`preloadCue()` on a non-BGM stream entry
  (e.g. the 42 stream-resident voice assets) assemble the stream into a decoded
  clip and cache it, because `CueController` voices call `loadClip()`.
- **Controller**: `CueController::init(manifest, provider)` constructs the
  internal `Mixer` at the manifest mix rate/channels (48,000 Hz stereo in the
  committed manifest) and configures the SE pool, voice slots and automatic
  duck triggers from the manifest. `AudioServiceConfig::overrideSePool` can
  replace SE pool capacity / per-cue limit before rendering starts (validated by
  `CueController::configureSePool`).

## Public API

### Configuration and lifecycle

```cpp
AudioService svc;
AudioServiceConfig cfg;
cfg.manifestPath = "data/audio/audio_cue_manifest.json"; // or manifestJson
cfg.catalogPath  = "data/audio/audio_catalog.json";      // or catalogJson
cfg.registry     = &registry; // mounted AssetRegistry, must outlive svc
// optional: providerOptions, masterVolume (default 1.0), overrideSePool
std::string err;
bool ok = svc.init(cfg, &err);
```

- `init()` fails with a descriptive `*error` and leaves the service
  uninitialized for: already initialized (`audio service already initialized`),
  null/unmounted registry, missing manifest/catalog path or JSON, invalid JSON,
  coverage failure, non-finite `masterVolume`, invalid SE pool override, or
  controller init failure. Success clears `*error`.
- Inline JSON takes precedence over file paths. `masterVolume` is clamped to
  `[0, 4]`.
- `shutdown()` releases controller, provider, rings, manifest/catalog and the
  int16 scratch buffer. It must only be called while no render thread is
  running (after `rt.stop()`/`rt.close()`); the service can be re-initialized
  afterwards.
- After `init`, the control thread submits requests; the audio thread renders;
  the control thread polls results/events. See [Threading contract](#threading-contract).

### Requests (control thread, single producer)

All request methods return an `AudioRequestId` (`uint64_t`, never 0 on
success). They return 0 (and increment `commandsRejected` or
`commandsDropped`) when the service is uninitialized, an argument is invalid or
the 256-entry command ring is full.

| Method | Behavior |
| --- | --- |
| `playAsset(target, PlayOptions)` | Resolve cue/asset and route by resolved category (BGM/SE/voice) |
| `playBgm(target, PlayOptions)`, `playSe(...)`, `playVoice(...)` | Category-checked playback (`WrongCategory` otherwise) |
| `stopBgm(slot, fadeOutMs=-1)`, `stopAllBgm(fadeOutMs=-1)` | Stop one slot (`A`/`B`) or both; negative fade uses the BGM crossfade duration |
| `setBgmPaused(slot, bool)` | Pause/resume a playing, non-stopping BGM slot (freezes fade progression and mutes its voice) |
| `stopSe(playbackId, fadeOutMs=0)`, `stopAllSe()` | Stop one active SE (0 = immediate, >0 = fade) or all |
| `stopVoice(playbackId, fadeOutMs=0)`, `stopAllVoices()` | Stop primary/queued voice; stopping the primary promotes the queue (except `stopAllVoices`) |
| `setMasterVolume(gain)` | Post-mix gain, finite, clamped `[0, 4]`; updates `masterVolume()` immediately and reverts if the ring is full |
| `setBusGain(bus, gain)`, `setBusMuted(bus, muted)` | Per-bus gain (`[0,4]`) / mute preserving gain (`Invalid bus`/non-finite rejected with return 0) |
| `setSoundClassGain(name, gain)`, `setSoundClassMuted(name, muted)` | Resolve manifest `sound_classes` entry to its bus (unknown name rejected at API boundary) |
| `setDuckTrigger(id, bus, gain, priority, attackMs, releaseMs)` | Create or update a duck trigger (controller clamps gain to `[0,1]`; negative durations sanitize to 0) |
| `setDuckTriggerActive(id, bool)` | Toggle a manual trigger; automatic triggers reject the change (`InvalidArgument`) |
| `clearDuckTrigger(id)`, `clearAllDuckTriggers()` | Remove one trigger or all triggers (including automatic ones) |

Target strings are limited to 63 characters (`kAudioServiceMaxTargetChars - 1`).
`PlayOptions` from g05 passes through unchanged: `loop` (`Auto`/`ForceLoop`/
`Once`), `variantIndex`, `volume` (`[0,4]`), `pan` (`[-1,+1]`), `fadeInMs`
(`<0` uses category default: BGM `mix.bgm_fade_in_ms`, others 0), `fadeOutMs`
(`<0` uses BGM `mix.bgm_crossfade_ms`), `priority` (`<0` uses asset priority),
`duckGain` (`>0` per-voice BGM duck override), `slot` (`Auto`/`A`/`B`),
`crossfade`.

### Results and events (control thread, single consumer)

- `pollResult(AudioCommandResult&)` drains up to 256 completed command results.
  Each result carries `requestId`, `kind`, `ok`, `status` (`CueStatus`),
  `playbackId`, `mixerVoice`, `slot`, `variantIndex`, `resolvedAssetId`,
  `resolvedCueName`. If the audio thread fills the 256-entry result ring,
  additional results are dropped and counted in `resultsDropped`; `pollResult`
  itself never drops.
- `pollEvent(AudioServiceEvent&)` drains up to 512 controller events:
  `BgmStarted`, `BgmFinished`, `BgmStopped`, `SeStarted`, `SeFinished`,
  `SeStopped`, `SeStolen`, `VoiceStarted`, `VoiceQueued`, `VoiceFinished`,
  `VoiceStopped`, `VoiceRejected`, with `playbackId`, `frame`, `slot`,
  `assetId`, `cueName` (strings truncated to 63 chars). Full ring drops are
  counted in `eventsDropped`.
- Callers must consume events regularly (e.g. once per game frame or audio
  block); if the 512-entry ring fills, new events are dropped and counted in
  `eventsDropped`.

### Render entry points (audio thread only)

| Method | Purpose |
| --- | --- |
| `render(float* interleavedStereo, size_t frames)` | Main render path: non-null buffer + `frames > 0` renders stereo float at the manifest mix rate (48 kHz). With `frames == 0` (null or non-null buffer) it pumps the command ring and publishes stats/events without advancing time. With `nullptr` and `frames > 0` it is a no-op. Uninitialized calls zero-fill `frames > 0`. Exceptions are caught, counted in `renderExceptions` and force zero output. |
| `renderInt16(int16_t* interleavedStereo, size_t frames)` | Converts float render output to `pcm_s16le` via `convertFloatToPcm16` (bit-identical to converting `render()` output); `frames == 0` with non-null buffer pumps commands; `nullptr` is a no-op. |
| `static renderCallback(void* user, float* out, size_t frames)` | `AudioRenderCallback` adapter: `user` must be `AudioService*`; `nullptr` user zero-fills; `nullptr` output is a no-op. Intended for `Ps4AudioRuntime::openWithCallback`. |

Output format from `render()` is interleaved stereo float, already clamped to
`[-1, 1]` by the mixer/master volume stage. `masterVolume <= 0` produces exact
zeros while timeline counters continue to advance. Audio samples for a one-shot
clip end on the exact clip sample (e.g. fixture 480-frame click at frame 480);
controller boundaries (natural finishes, fade steps, duck envelopes, event
`frame` stamps) advance every 64-frame quantum (`mix.fade_quantum_frames`), so
`SeFinished` for that click is stamped at frame 512 once the boundary is polled.

### Preload helpers (control thread, rendering quiescent)

- `bool preloadAsset(assetId)` warms the decoded clip cache for an exact asset
  ID via `AssetRegistryCueAssetProvider::loadClip` (cache hits still return
  true; unknown, missing, mismatched or unsupported assets return false and
  increment `preloadFailures`). Passing a stream asset ID directly decodes the
  full stream into the cache, so normally use `preloadCue` for cue lists.
- `size_t preloadCue(cueOrAsset)` resolves a cue name, exact asset ID, or
  unique asset base name; skips BGM-category assets (streamed on demand);
  returns the number of assets successfully preloaded. Use during loading
  screens / before `rt.start()` to avoid cache-miss decoding on the audio
  thread.

### Stats

`stats()` returns atomically published `AudioServiceStats`: frame/render-call
counters, command/result/event ring counters, play outcomes
(`playRequests/playOk/playFailures/assetUnavailable`), `renderExceptions`,
`masterVolume`, per-bus gains (`bgmDuckFactor`, `bgmGain`, `sfxGain`,
`voiceGain`, `uiGain`, `masterBusGain`) and active counts (`activeBgm`,
`activeSe`, `activeVoice`, `activeMixerVoices`). `providerStats()` returns the
provider's classified counters and cache gauges; `provider()`, `controller()`,
`manifest()` and `catalog()` are inspection accessors that are only safe while
rendering is quiescent.

## Metadata: catalog and cue/asset resolution

`tools/audio/build_audio_catalog.py` joins
`analysis/audio/audio_fragment.json` (x02: 988,820,236 raw bytes across
pcm_s16le assets) with `data/audio/audio_cue_manifest.json` (g05: 100 cues, 890
assets) into `data/audio/audio_catalog.json`:

- 890 entries: **73 stream** (chunked assets), **817 ondemand**, 33 loop assets.
- Categories: bgm 31, me 6, se 144, voice 709. Priorities: P0 108, P1 73,
  P2 698, P3 11. Channels: mono 699, stereo 191. Rates: 44.1 kHz 1, 48 kHz 889.
- Source hashes recorded in the catalog and asserted by tests:
  fragment `aa328659d8e1ac15a6a9f4680ef2da583080b86c3c8ad52bcb6b4e8c870b9c85`,
  manifest `2d0a4858e23551807c5533aa64a36a3396aaf4e8909f71bda5042e98bafc4fa3`.
- Catalog file SHA-256:
  `847cc4799802ce16db272529de4e3683f1c8ba7503a86c3f9d71032f5dbc4a92`.
- Regenerate / verify deterministically:
  `python tools\audio\build_audio_catalog.py` and `--check` (fails if the
  committed file is stale).

Resolution at runtime follows g05 `CueController`:

1. Cue name (`SC_*` SoundCue with variants, `CS_*` EventScript cue) is looked
   up first (`CueManifest::findCue`); asset ID next; else unique base asset
   name (`findAssetsByName`). Unknown names yield `CueNotFound`; ambiguous base
   names yield `AssetAmbiguous`; `CS_*` event cues are lookup-only
   (`NotPlayable`). `CS_*` cues do resolve referenced assets for `preloadCue`.
2. Resolved asset must exist in the catalog, the catalog path must exist in the
   mounted AssetRegistry, and catalog/registry metadata (channels, sample rate,
   PCM format, payload size/alignment) must agree. Provider failures return
   `nullptr` and increment exactly one classified bucket (`catalogMisses`,
   `registryMisses`, `metadataMismatches`, `unsupportedFormats`,
   `decodeErrors`, `streamChunkErrors`); `unexplainedMissing` is a regression
   guard that must stay 0.
3. Missing assets fail gracefully: `play*` returns a result with
   `status == CueStatus::AssetUnavailable` (or `CueNotFound` for unknown
   names), `ok == false`, `resolvedAssetId`/`resolvedCueName` filled when
   known, `AudioServiceStats::assetUnavailable` and the controller's
   `missingAssets` counter incremented, and no mixer voice is created. No
   exceptions cross the render boundary.

Real committed metadata summary: mix `sample_rate=48000`, `channels=2`, buses
`Master/BGM/SFX/Voice/UI` at 1.0, BGM slots A/B, fade-in 100 ms (4,800 frames),
crossfade 400 ms (19,200 frames), quantum 64 frames, SE pool 16 (max 24,
per-cue limit 4), voice slots 2, priorities P0..P3 = 3..0, automatic ducking
`voice_active -> BGM gain 0.398, attack 50 ms, release 250 ms, priority 30`,
sound classes `SC_Master->Master`, `SC_BGM->BGM`, `SC_SE->SFX`,
`SC_Voice->Voice`.

## Playback and mixing behavior

- **BGM streaming/looping**: two streaming slots (`A`, `B`; `Auto` picks the
  first inactive slot, else the older sequence). `LoopMode::Auto` loops only
  when the resolved SoundCue (if any) is not `"once"` and the asset default is
  loop; `ForceLoop`/`Once` override. Crossfade (`crossfade=true`) fades the
  previous track out over the crossfade duration while fading the new one in on
  the other slot; fade-out tracks emit `BgmStopped` when complete. Natural
  one-shot completion emits `BgmFinished` at the first 64-frame boundary after
  the stream ends. Streams rewind on loop; `streamRewinds`/`streamChunksLoaded`
  are tracked by the provider.
- **SE pool/limits**: active SEs are limited by pool capacity, per-cue limit
  (`sePoolMaxPerCue`, keyed by cue name for cue plays or asset ID for bare
  asset plays) and the mixer voice budget. When the pool is full, the victim
  is the lowest-priority (P0=3 .. P3=0; `PlayOptions::priority >= 0` overrides)
  and, on ties, oldest active SE. If the incoming priority is lower than the
  victim (`victim.priority > priority`), the request fails with `PoolFull`;
  otherwise the victim is stolen (`SeStolen` event + `seStolen` stat) and the
  new SE starts. Per-cue overflow fails with `PerCueLimit`. SE pan/volume,
  `LoopMode::Once` on looping assets and looping (`ForceLoop` / looping
  default) are supported.
- **Voice lines**: category must be `voice`. First line becomes primary;
  second line queues (result `Ok`, assigned `playbackId`,
  `mixerVoice == kInvalidVoiceHandle`, `VoiceQueued` event); more calls return
  `VoiceBusy` + `VoiceRejected` event. Stopping/finishing the primary promotes
  the queued line (`VoiceStarted`); `stopAllVoices` clears both without
  promotion.
- **Ducking**: automatic triggers come from the manifest (`voice_active`
  active while a primary voice is playing, target BGM, gain 0.398, attack
  50 ms, release 250 ms, priority 30). A per-voice `PlayOptions::duckGain > 0`
  overrides the automatic trigger's gain for that voice. Manual triggers are
  created inactive via `setDuckTrigger`; `setDuckTriggerActive` toggles them.
  On each bus the active trigger with the **smallest gain** (strongest
  attenuation) wins; ties break by higher priority, then lexicographically
  smaller ID. Attack/release ramps are linear over the configured milliseconds
  in 64-frame boundary steps; zero attack/release or equal target/current snap
  immediately. `setDuckTrigger` on an automatic ID updates its rule but keeps
  it automatic; `clearDuckTrigger`/`clearAllDuckTriggers` remove automatic
  triggers too.
- **Buses and SoundClass**: `BusId::{Master,BGM,SFX,Voice,UI}`. Mixer sums
  non-master buses and applies the Master bus once, clamping to `[-1, 1]`.
  `setBusGain` clamps to `[0, 4]`; `setBusMuted` mutes without changing the
  published gain (`stats().*Gain = base gain * duck envelope`). SoundClass
  gain/mute calls resolve through the manifest's `sound_classes` map and write
  the corresponding bus state (`SC_Master` scales all buses).
- **Master volume**: post-mix output gain independent of the Master bus;
  finite values clamp to `[0, 4]`; `<= 0` fills exact zeros; non-1 values
  multiply and clamp the mixed output.
- **Mixer pan/gain semantics** (verified in `dg_audio_service_tests`): mono
  voices use constant-power panning (center gain `cos(pi/4)`,
  `0.70710678`); stereo voices use balance (`L = volume*(pan>0 ? 1-pan : 1)`,
  `R = volume*(pan<0 ? 1+pan : 1)`), so hard right silences L and keeps R at
  full voice gain. One-shot clips finish on the exact final source sample
  (a 480-frame 48 kHz clip outputs frames [0, 480) and silence from 480). A
  44.1 kHz clip (441 source frames) is stepped at 44100/48000 per output frame:
  tests verified constant output across frames [0, 480), silence from frame
  481, and accept either value at frame 480 (floating-point accumulation can
  place the final sample there).

## Threading contract

| Thread | Allowed operations |
| --- | --- |
| Control/game thread (single producer/consumer) | `init`, `shutdown`, `preloadAsset`, `preloadCue`, all request methods, `pollResult`, `pollEvent`, `stats`, `masterVolume`; quiescent-only accessors (`providerStats`, `provider`, `controller`, `manifest`, `catalog`) only when no render thread runs |
| Audio thread (single consumer) | `render`, `renderInt16`, `renderCallback`; never concurrently with each other |
| `Ps4AudioRuntime` internal audio thread | Calls `AudioService::renderCallback` from `renderBlock` (256-2048 frame blocks); drains its own runtime command ring first (bus/stop runtime commands are ignored in callback mode; `Pause`/`Resume`/`Seek`, software output gain/mute, hardware volume and clock still apply) |

- The request ring is a fixed-capacity SPSC ring (256 entries) of
  trivially-copyable fixed-size commands; push/pop use acquire/release
  atomics and never allocate. Request methods validate arguments and copy
  target strings into 64-byte buffers before pushing. Only
  `setSoundClassGain/Muted` construct a short `std::string` lookup key on the
  control thread to resolve the manifest's `sound_classes` map.
- Result ring capacity 256, event ring capacity 512; producers (audio thread)
  never block on a full ring, they drop and increment `resultsDropped` /
  `eventsDropped`. On the audio thread, `processCommands()` constructs
  `std::string` IDs for `SetDuckTrigger`/`SetDuckTriggerActive` before calling
  the single-threaded `CueController`, and controller transitions allocate
  event strings/vectors.
- `stats()` reads atomics published at the end of command processing/render;
  safe while the audio thread runs. It is a coherent per-field snapshot, not a
  cross-field transaction.
- Shutdown/order rule: create the service and mount/keep the AssetRegistry
  alive, `init`, submit preloads, open/start `Ps4AudioRuntime` with
  `&AudioService::renderCallback` and `&service`, then on teardown
  `rt.stop()` -> `rt.close()` -> `service.shutdown()` -> destroy runtime,
  service, registry in that order. The service must stay alive until
  `rt.close()` has joined the audio thread.
- Never call `play*`/`stop*`/`set*` from the audio thread and never call
  `render*` from the game thread while the runtime is running.

## PS4 AudioOut integration contract

`s02` owns the real `sceAudioOut` backend (48 kHz S16 stereo MAIN port, only
format OpenOrbis exposes); `s11` wraps it in `Ps4AudioRuntime` with the
dedicated audio thread, blocking output, pause/resume/seek, output gain/mute,
hardware volume and A/V clock. r20 plugs into the s11 callback path:

```cpp
// Setup (control thread)
dg::assets::AssetRegistry registry;
// AssetRegistry::mount(...) for the game's asset pack(s) ...
AudioServiceConfig cfg;
cfg.manifestPath = "data/audio/audio_cue_manifest.json";
cfg.catalogPath  = "data/audio/audio_catalog.json";
cfg.registry     = &registry;
AudioService service;
std::string err;
if (!service.init(cfg, &err)) { /* report err */ }
service.preloadCue("SC_ClickButton"); // optional, while quiescent

Ps4AudioRuntimeConfig rtCfg;           // backend.blockFrames 256..2048 step 256
Ps4AudioRuntime runtime(rtCfg);
if (!runtime.openWithCallback(AudioSpec{48000, 2}, &AudioService::renderCallback,
                              &service, &err)) { /* report err */ }
if (!runtime.start()) { /* report failure */ }

// Game thread: lock-free, non-blocking requests
const AudioRequestId req = service.playSe("SC_ClickButton");
// ... later, once per frame:
AudioCommandResult result;
while (service.pollResult(result)) { /* request completion / cue status */ }
AudioServiceEvent event;
while (service.pollEvent(event)) { /* SeStarted/SeFinished/... */ }

// Teardown (control thread)
runtime.stop();    // joins the audio thread and aborts a blocked output
runtime.close();
service.shutdown();
```

- The render callback is invoked on the runtime's audio thread with
  interleaved stereo float frames and block size = `rtCfg.backend.blockFrames`
  (256..2048 step 256; default 1024 in s11, 256 used in the r20 integration
  test). `AudioService::render` handles arbitrary frame counts, processing
  controller boundaries every 64 frames; the runtime converts float to S16 for
  `sceAudioOutOutput` (host tests use the fake device).
- Do not attach `openWithController`/`openWithMixer` simultaneously with
  `openWithCallback(&service)`: the service already owns the controller/mixer.
  Runtime command-ring commands of types `SetBusGain`/`SetBusMuted`/
  `StopAllVoices` are intentionally ignored in callback mode; use the
  service's own request API instead (it is also lock-free).
- `renderInt16` is available for hosts/tests that want S16 output directly
  (bit-identical to `convertFloatToPcm16(render())`), but the PS4 runtime path
  uses `renderCallback` (float) and the runtime/backend owns S16 conversion.
- The audio thread never touches files directly; AssetRegistry streams read
  from mounted in-memory packs. I/O only happens at mount time on the control
  thread.

## Performance budget and measurements

Measured on the host (Windows, AMD EPYC 7763 VM with 4 logical CPUs, MinGW
g++ 14.2.0, CMake Release `-O3 -DNDEBUG`, Ninja) using a throw-away benchmark
harness built against `dg_audio_service` and the synthetic fixture (BGM stream
`bgm/LoopBgm` = 3,000 stereo frames; looping SEs `se/ExpGauge_Loop` x2,
`se/ClickButton`, `se/YourMemoOpen`; voice `voice/Line` 2,400 mono frames),
2,000 blocks x 1,024 frames = 2,048,000 frames (~42.67 s of 48 kHz audio) per
scenario, draining events each block. Two benchmark runs were taken (before and
after a comment-only header edit); totals varied by up to ~20% between runs on
this shared VM, so the later-run values are shown with earlier-run values in
parentheses where they differ:

| Scenario (Release host) | Active mixer voices | Elapsed (latest; earlier run) | ns / frame | Realtime multiple |
| --- | --- | --- | --- | --- |
| Idle / silence | 0 | 14.98 ms (15.06) | 7.32 | ~2,848x |
| BGM stream (looping 3,000-frame stream) | 1 | 59.06 ms (48.41) | 28.84 | ~722x |
| BGM + 4 looping SE | 5 | 146.03 ms (124.38) | 71.30 | ~292x |
| BGM + 4 looping SE + voice with automatic ducking | 6 | 144.29 ms (143.52) | 70.45 | ~296x |

- Command round-trip: 5,000 iterations x (64 `setBusGain` pushes + one 64-frame
  render + result drain) = 320,000 commands in 36.85 ms (run 1: 44.03 ms) ->
  **115.1 ns per command** (run 1: 137.6 ns) including the render and result
  polling; 0 dropped, 0 rejected.
- Real metadata load (control thread, 10 runs): manifest (890 assets, 100
  cues) + catalog (890 entries) parse + full coverage validation best
  **12.37 ms** (run 1: 12.56 ms) (`CueManifest::loadFromFile` +
  `AudioCatalog::loadFromFile` + `validateAgainstManifest`). Do this and
  `preloadCue` during a loading screen, not on the audio thread.
- Fixture `AudioService::init` (small synthetic metadata, includes provider +
  controller construction + full coverage check): median **~0.33 ms** per run
  over 20 runs (first cold run 0.73 / 0.75 ms).
- Audio budget context: a 1,024-frame block at 48 kHz is 21.33 ms. The heaviest
  measured host mix (6 voices incl. streaming BGM, looping SEs, resampling
  44.1 kHz SE, voice + ducking) costs ~0.072 ms per 1,024-frame block
  (~70-71 ns/frame), i.e. under 0.4% of the block budget on this host.

**Caveats (confirmed by code inspection, not measured on PS4):**

- These are host x86-64 numbers from a Release benchmark build while the
  correctness suite was a Debug build; they are not PS4 timings. PS4 CPU and
  memory bandwidth are slower, and the audio thread competes with the game
  thread; keep a wide margin and re-measure on hardware.
- The steady-state render path performs no file I/O, locks or logging, but the
  existing g05/d06 code is not allocation-free: `Mixer::mixAndMaster` assigns
  `busScratch_` on every render call (capacity grows to the largest block);
  `CueController` allocates/copies strings and vector entries on transitions
  and events; stream FIFOs can grow on first fill; cache-miss clip decodes
  allocate clips (up to 64 MiB cache budget); `renderInt16` resizes its float
  scratch buffer when a larger block is requested. Preload the cues needed for
  a scene, keep blocks at 1024-2048 frames if possible, and avoid flooding
  events/commands beyond ring capacity.
- Streaming chunk reads come from in-memory asset packs (no synchronous disk
  I/O on the audio thread); if the game later streams packs from storage, the
  provider's read path must be revisited.

## Verification performed

All commands were run in this workspace on 2026-12-29 (Windows host, MinGW
g++ 14.2.0, CMake 3.31.6, Ninja, Python 3.12). The temporary build directory
was `C:\Users\RDP\AppData\Local\Temp\opencode\build-r20-verify` (not committed);
after rebasing onto `origin/main` `e40ff99` the same targets were rebuilt and
re-run in `C:\Users\RDP\AppData\Local\Temp\opencode\build-r20-debug` with the
same results (12 suites / 3,265 checks / 0 failures; ctest 5/5 in 0.69 s).
An all-target root host build on that main revision currently stops in
`src/ui/screens/screen_manager.cpp` (an out-of-scope r13 UI file untouched by
r20); the r20/audio targets and their dependencies build cleanly.

1. Catalog check:
   `python tools\audio\build_audio_catalog.py --check` ->
   `AUDIO_CATALOG_OK entries=890 stream=73 ondemand=817 sha256=847cc4799802ce16db272529de4e3683f1c8ba7503a86c3f9d71032f5dbc4a92`
   (exit 0).
2. Host build:
   `cmake --build <temp>/build-r20-verify --target dg_audio_service_tests` ->
   clean compile (no warnings) and link.
3. Offline-render tests (direct run with `--fixture-dir <temp>/src/audio/audio_service_fixture`):
   12 suites, **3,265 checks, 0 failures**, exit 0; repeated 5 times with
   identical `ALL PASS checks=3265 failures=0`:
   - `real_data` 141 checks (catalog counts/hashes, manifest/catalog coverage,
     real metadata)
   - `catalog_validation` 62 (schema/integrity/error paths)
   - `provider` 191 (decode, streams, LRU cache, classified missing cases)
   - `init_uninitialized` 480 (uninitialized contract, init errors, inline
     JSON, clamping, SE pool overrides, re-init)
   - `rings_and_rejection` 1,389 (256 command ring saturation/drop/revert,
     256 result ring, 512 event ring overflow, argument validation)
   - `bgm` 180 (fade-in defaults, one-shot finish, crossfade, explicit slots,
     pause freeze, category routing)
   - `se_runtime` 167 (stereo/mono pan laws, 48 kHz/44.1 kHz clip end frames,
     per-cue limits, loop modes, pool steal/priority, missing/unsupported
     classes)
   - `voice_and_ducking` 186 (automatic ducking envelope, per-voice duck
     override, 2-slot voice queue + promotion, manual triggers, automatic
     trigger protection, strongest-attenuation/priority selection, attack
     125 ms / release 250 ms sample-accurate ramps)
   - `mixer_controls` 134 (master volume clamp/zero/revert-on-NaN, bus gain
     clamp/mute preserving gain, SoundClass routing for SC_SE/SC_Master/
     SC_BGM/SC_Voice/SC_UI, invalid class rejection)
   - `preload_and_adapters` 237 (preload counters/cache hits, BGM skip,
     renderInt16 bit-equivalence, callback adapter, null/zero-frame handling)
   - `ps4_runtime_integration` 79 (openWithCallback validation, real
     `Ps4AudioRuntime` dedicated audio thread + blocking fake device + 256-frame
     blocks rendering a click through `AudioService::renderCallback`, telemetry
     and result/event delivery)
   - `threaded_spsc_smoke` 19 (3,000 commands from control thread while audio
     thread renders, result polling, final gain/bus state)
4. `ctest --test-dir <temp>/build-r20-verify -R "^(dg_audio_tests|dg_ps4_audio_out_tests|dg_ps4_audio_runtime_tests|dg_audio_cue_tests|dg_audio_service_tests)$" --output-on-failure`:
   **5/5 passed** in 0.83 s (0.05 / 0.01 / 0.08 / 0.16 / 0.50 s), confirming
   no regressions in the existing audio/cue/runtime suites (including the
   AssetRegistry changes). On the rebased tree the same 5 audio tests plus
   `dgpack_cpp_probe_fixture`, `dgpack_cpp_tests`, `asset_registry_cpp_tests`
   and `asset_registry_fixture_validator` passed: **9/9 in 0.94 s**, confirming
   the `AssetRegistry::stream_chunk_into()` addition did not regress dgpack or
   AssetRegistry behavior.
5. Performance benchmark: Release build (`-DCMAKE_BUILD_TYPE=Release
   -DDG_BUILD_TESTS=OFF`) of `dg_audio_service`, results in the table above.

Failures encountered and resolved during development (for the record):

- `test_audio_service.cpp` had a stale `std::string err` carried into the
  coverage-mismatch init test (`fixtureManifest.loadFromFile(...)` sees a
  non-empty error buffer); fixed in the test by clearing `err` before the
  call, leaving the shared `CueManifest::loadFromJson` contract unchanged.
- Two `CHECK_RANGE` assertions in the duck envelope test initially passed
  sample indices (`rest.samples.size() - 128`) instead of frame indices
  (`6016 - 128` / `12032 - 128`), producing `invalid frame range`; fixed to
  frame indices. A leftover unused `hasEventType` helper caused
  `-Wunused-function`; removed. All subsequent builds are warning-free and
  3,265/3,265 checks pass.

## Known limitations and next steps

- **PS4 hardware is unverified.** Host tests prove the callback contract with
  the s11 runtime fake device; audio-thread timing and `sceAudioOutOutput`
  behavior on a PS4 console still need the s11 console verification steps.
- **PS4 cross-compile of r20 is unverified.** The r20 sources use only portable
  C++17/20 (`std::atomic`, `std::thread` only in the s11 runtime) and no
  PS4-specific headers directly; run the Orbis toolchain build of
  `dg_audio_service` in Linux CI before hardware testing.
- **Real-time cleanliness.** See the caveats above: per-call mixer scratch
  assignment, controller event/string allocations on transitions, duck-trigger
  command string copies, cache-miss decode allocation. Follow-up work could
  pool the mixer scratch buffer, reserve controller event capacity, and avoid
  the `std::string` construction in `processCommands()` for duck triggers.
- **Game-loop integration.** `AudioService` is a library plus tests; the game
  runtime still needs to own one service + `Ps4AudioRuntime` instance, mount
  the real asset packs, call `init`/`preloadCue` on a loading screen, pump
  `pollResult`/`pollEvent` each frame, and route existing audio calls through
  the request API. That integration belongs to a follow-up task on the main
  game loop.
- **UI bus.** The committed g05 manifest has no `SC_UI` class (only
  SC_Master/SC_BGM/SC_SE/SC_Voice); the `UI` bus can still be driven directly
  with `setBusGain(BusId::UI, ...)` and the fixture manifest exercises
  `SC_UI`. Extend the manifest if a UI SoundClass is introduced.
