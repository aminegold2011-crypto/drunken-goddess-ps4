# P01-D — single VideoService wiring proposal (agent-12, fix05)

Review target: `origin/agent-2/p95` @ `a520f1f1` (`C:\dgps4-a12\work\fix05_p95_wt`).
Line numbers are for that tree. This file is a review + concrete wiring
proposal for the owner (agent-44) / integrator; agent-12 did not edit product
sources (helper branch carries tools, evidence and this proposal only).

## 1. Confirmed defects on a520f1f1

### D1 — Two independent `VideoService` instances per process

* **Ports instance (real path)**: `src/ps4_app/ps4_runtime_ports.cpp:418-490`
  creates `impl_->video` with `makePs4VideoServiceConfig(*impl_->presenter, ...)`
  (`src/runtime/ps4_video_presentation.cpp:7-16`: backend `Ps4Decode`,
  uploader `&presenter`, audioSync `Ps4AudioOutClock`) and overwrites
  `paths.app0Root = paths.app0Mount = kApp0Root` (L428-429). It also creates
  `impl_->presentation` (`Ps4VideoPresentation`, L444-445) and loads the
  manifest candidates (L448-489). This is the only instance with an uploader,
  a payload root and a video clock.
* **Engine instance (dead duplicate)**: `src/ps4_app/runtime_engine.cpp:511-531`
  builds a second `std::make_unique<VideoService>(VideoServiceConfig{})`
  (default backend `Auto`, audioSync `AudioMaster`, `uploader == nullptr`,
  `paths.app0Root` empty) using the same manifest path and stores it in
  `Impl::video_service`. `src/ps4_app/ps4_entry.cpp:447` passes the same
  `movies_manifest` to both configs, so both instances load the same catalog
  and both count 85 movies (`status.video_movie_count` comes from the engine
  copy, L525).
* **Both update every frame**: `RuntimeEngine::Impl::FrameStepper::tick`
  (`runtime_engine.cpp:279-282`) calls `owner.video_service->update(dt)` on
  the engine copy. Engine ticks run from
  `RuntimeEntryBridge::handlePortsOverlay` (`ps4_entry.cpp:277`), which the
  ports invoke as the overlay callback inside
  `Ps4VideoPresentation::tick` (`src/runtime/ps4_video_presentation.cpp:80`
  updates the ports service, L129 calls `presenter_->present(request, overlay)`).
  So every presented frame advances two players; if the engine copy ever had a
  movie open, the two would advance with different clock modes.
* **The engine copy can never play**: if anything called
  `engine.video_service->preload(...)`, it would fail at
  `src/runtime/video_service.cpp:416-418` (`activeUploader_ == nullptr`:
  "video preload failed: no frame uploader or renderer configured") and, with
  an uploader injected, at `src/runtime/video_catalog.cpp:449-455`
  (`VideoPathConfig.app0Root is empty`). `RuntimeEngineConfig`
  (`src/ps4_app/runtime_engine.h:137-192`) has no way to inject the ports
  service, and `teardown_modules()` (`runtime_engine.cpp:616`) resets only its
  own copy.

### D2 — No production caller of `preload()` / `play()` on either instance

* `Ps4RuntimePorts` (`ps4_runtime_ports.cpp`) has **no** call to
  `preload()`, `play()`, `pause()`, `seek()` or `Ps4VideoPresentation::preload()`
  anywhere; `ps4_entry.cpp` only stores the presentation in the overlay bridge.
  `stats().playCalls` stays 0, so the canonical `video:` marker branch at
  `ps4_runtime_ports.cpp:636` (`movie != nullptr && stats.playCalls > 0`) is
  unreachable on device and no movie, including the EN/JP/SC boot logos, is
  ever decoded or presented.
* `src/bootslice/boot_slice.cpp:1050-1250` `ConvertedBootMediaPlayer` only
  verifies `analysis/video/video_inventory.json` records and advances a
  deterministic `elapsed += dt` timer; `play()` checks metadata, `update()`
  never touches MP4 bytes. Its comment at L11 states the MP4 payload is not
  read.
* Corroboration (independent): agent-8 and agent-47 reports (`fix05-agent-8.md`,
  `fix05-agent-47.md`) and agent-41's par08 report all reached the same
  conclusion (0 production preload/play, playCalls 0, boot logo timer fake).

### D3 — `RuntimeEngine` does not expose the single service to the entry point

`ps4_entry.cpp` sequence today:

1. L440 construct `Ps4RuntimePorts ports(...)` (no VideoService yet — created in
   `prepareTitle()` called by `facade.start()`).
2. L443-474 build `RuntimeEngineConfig`; L476 construct `RuntimeEngine engine`.
3. L486 `facade.start(ports)` → `initializePlatform`, `preparePackage`,
   `prepareTitle` (creates ports `video` + `presentation` + loads manifest),
   `enterInteractive`.
4. L512 `engine.initialize()` → engine creates its own copy (L511-531).
5. L522 `engine.start()` → `run_boot_to_title()` runs the boot slice
   synchronously (`boot_slice.cpp` timer, reaches Title immediately, no frames).
6. L541 `facade.pump(ports, max_frames)` → each frame
   `ports.stepFrame(dt)` → `presentation->tick(dt, overlay)` → overlay callback
   → `engine.tick(dt)` → `flow_stepper.tick` → `video_service->update(dt)`.

## 2. Recommended fix — one VideoService owned by the ports

Keep `Ps4RuntimePorts` as the single owner (it is the only object with the GNM
presenter uploader, `/app0` payload root and `Ps4AudioOutClock`, and the
presenter contract requires `update()` before `present()` — see
`ps4_video_presentation.h:53-60`).

### Step 1 — ports accessors (`src/ps4_app/ps4_runtime_ports.h`)

```cpp
namespace dg::runtime {
class VideoService;
class Ps4VideoPresentation;
}
// ... in Ps4RuntimePorts public:
  // Single product VideoService/Presentation created in prepareTitle() when
  // enable_video is true (nullptr before prepareTitle or when disabled).
  dg::runtime::VideoService* videoService() noexcept;
  dg::runtime::Ps4VideoPresentation* videoPresentation() noexcept;
  // Real movie control for the product flow (boot logo, story videos):
  // preload() runs VideoService::preload + Ps4VideoPresentation::syncVideo;
  // playMovie() calls VideoService::play; stopMovie() stops and clears.
  bool preloadMovie(std::string_view movieKey,
                    const dg::video::PlaybackOptions& options = {},
                    std::string* error = nullptr);
  bool playMovie(double fadeInSeconds = -1.0);
  void stopMovie();
```

Implementation in `ps4_runtime_ports.cpp`:
`videoService()` returns `impl_->video.get()`;
`videoPresentation()` returns `impl_->presentation.get()`;
`preloadMovie()` returns `impl_->presentation ? impl_->presentation->preload(movieKey, options, error) : fail(...)`;
`playMovie()` returns `impl_->video && impl_->video->play(fadeInSeconds)`;
`stopMovie()` calls `impl_->video->stop()` when present.
(`Ps4VideoPresentation::preload` already calls `syncVideo()` =
`presenter_->configureVideo(service_->videoInfo())`.)

### Step 2 — engine accepts an injected service (`runtime_engine.h/.cpp`)

In `RuntimeEngineConfig` (`runtime_engine.h:147` area) add:

```cpp
  // Optional externally owned single VideoService (PS4 ports). When non-null
  // the engine only observes its catalog/state: it does not construct, update
  // or destroy it (the ports' Ps4VideoPresentation::tick advances it once per
  // frame before presenter->present invokes the engine overlay/tick).
  dg::runtime::VideoService* external_video_service = nullptr;
```

In `RuntimeEngine` add a deferred setter (needed because the ports create the
service inside `facade.start()` at L486, after the engine is constructed at
L476 — calling the setter between L492 and L512 is safe because
`engine.initialize()` runs at L512):

```cpp
  // Must be called before initialize()/start(). Pass nullptr for the engine's
  // own manifest-only service (host/CLI flow).
  void setExternalVideoService(dg::runtime::VideoService* service) noexcept;
```

In `runtime_engine.cpp`:

* `Impl` keeps `std::unique_ptr<dg::runtime::VideoService> video_service;`
  (owned fallback) and adds `dg::runtime::VideoService* external_video_service
  = nullptr;`. Helper `VideoService* activeVideo() { return
  external_video_service ? external_video_service : video_service.get(); }`.
* `initialize()` L511-531:

```cpp
  if (config.enable_video) {
    if (external_video_service != nullptr) {
      status.video_manifest_loaded = external_video_service->hasCatalog();
      status.video_movie_count = external_video_service->catalog().size();
      if (!status.video_manifest_loaded && !config.allow_missing_assets) {
        return fail(error, "video manifest load failed: injected VideoService has no catalog");
      }
    } else {
      // existing owned-construction block unchanged
    }
  }
```

* `FrameStepper::tick` L279-282:

```cpp
  if (owner.external_video_service == nullptr && owner.video_service &&
      owner.status.video_manifest_loaded) {
    owner.video_service->update(dt);  // host/CLI path only
  }
```

  (Do NOT also update the injected service here: the ports' overlay callback
  runs inside `Ps4VideoPresentation::tick` after `service_->update(dt)`;
  updating again would double-advance the player and the audio clock each
  frame.)

* `teardown_modules()` L616: only `video_service.reset();` (owned fallback).
  Never reset `external_video_service` from the engine; `ps4_entry.cpp` keeps
  `ports` alive until after `shutdown_engine_and_facade()`.

### Step 3 — entry wiring (`ps4_entry.cpp`)

```cpp
  // after facade.start(ports) succeeds (ports.prepareTitle created video+presentation)
  engine.setExternalVideoService(ports.videoService());
  // ... existing engine.initialize(&engine_error) at L512
```

`engine.status().video_movie_count` then reads the ports catalog (85), the
duplicate owned service is never constructed, and there is exactly one
`VideoService` instance. `RuntimeEntryBridge::handlePortsOverlay` still runs
engine ticks, UI overlay draw and flow transitions inside the GNM frame.

### Step 4 — trigger real boot-logo / movie playback

`engine.start()` (L522) synchronously runs the ~40.55 s boot-slice metadata
timer inside `run_boot_to_title()` before the first frame; the real logo must
instead be decoded/presented by `ports` over real frames. Two options:

**Option A (minimal, recommended for fix05): play the localized logo before
the metadata boot slice.**

1. In `ps4_entry.cpp`, after `engine.initialize()` and before `engine.start()`,
   resolve the logo movie key from `launch.language` / `engine.status().boot_language`:
   EN -> `T_PRERENDER_OP_EN`, JP -> `T_PRERENDER_OP_JP`, SC -> `T_PRERENDER_OP_SC`
   (lookup via `ports.videoService()->catalog().find(name)`, same keys as
   `analysis/video/prepared_movies_manifest.json` filenames;
   `ports.videoService()->catalog()` resolves by filename).
2. `ports.preloadMovie(key, options, &err)` — real OpenH264 decode of frame 0
   uploaded through the presenter (uploader = `Ps4VideoPresenter`).
3. Permit boot-logo-only presentation: in `handlePortsOverlay`, when the
   engine is not running yet but a ports boot-logo playback is active, skip
   `dispatchEntryFlowInput`/`engine->tick` and draw nothing (return true) so
   `presenter_->present()` draws the movie quad on black.
4. `ports.playMovie()` then `facade.pump(ports, N)` where N covers the logo
   duration at 60 Hz (manifest `output.duration` 40.541667 s -> e.g. 2433
   frames, or add `RuntimeFacade::pump_until(ports, predicate)` polling
   `ports.videoService()->state() == Ended || Error`).
5. After the logo reaches `Ended` (or is skipped):
   `ports.stopMovie()`, then `engine.start()`/`run_boot_to_title()` proceeds
   to Title as today.
6. For later story movies (EventRouter `Movie` nodes / UI actions): route
   `playMovie(movieKey)` through the same `ports.preloadMovie` + `playMovie`
   from the entry's flow dispatch (`dispatchEntryFlowInput`) or an engine
   callback (`RuntimeEngineConfig::movie_request` callback implemented in
   `ps4_entry.cpp` calling `ports`). `VideoService::update` inside
   `Ps4VideoPresentation::tick` then emits the canonical `video:` marker at
   `ps4_runtime_ports.cpp:636-665` from real playback state
   (`playCalls > 0`, `framesPresented > 1`).

**Option B (more faithful, larger): frame-driven boot flow.** Add a
`RuntimeEngineConfig::defer_boot_flow = true` mode where `start()` sets
`running=true` without running the slice, and the entry drives the logo movie
through ports while the boot UI overlay renders; when the movie ends (or
after `boot_config` logo timing) the entry calls `engine.runBootToTitle(...)`
with the media player wired to real playback state. Option B removes the
duplicate metadata timer instead of running it after a real logo pass.

### Step 5 — regression tests to add (host, no console required)

* Unit: construct `RuntimeEngine` with `external_video_service` pointing at a
  `VideoService` built with a fake/in-memory uploader and a loaded manifest;
  assert `initialize()` does not create an owned service and `tick()` does not
  call `update()` on the injected service (inject a mock or compare
  `stats().updates` before/after).
* Host PS4 presentation test (`tests/runtime/ps4_video_presentation_tests.cpp`
  pattern): ports-equivalent wiring with `Ps4VideoPresentation` + manifest +
  host decode hook; `preloadMovie("T_PRERENDER_OP_EN")` + `playMovie()` +
  N ticks -> `stats().playCalls == 1`, `framesPresented > 1`, state `Ended`.
* Guard: grep test / CI check that no `std::make_unique<dg::runtime::VideoService>`
  remains in `ps4_runtime_ports.cpp` / `runtime_engine.cpp` when injected, and
  that `ps4_entry.cpp` contains `setExternalVideoService(ports.videoService())`.

## 3. Status

Not applied by agent-12 (helper scope). agent-8 and agent-47 confirmed the same
gaps independently; owner agent-44 should decide Option A vs B and apply with a
host test + `ps4_entry` smoke. No console hardware is available here, so only
host/cross-build verification is possible.
