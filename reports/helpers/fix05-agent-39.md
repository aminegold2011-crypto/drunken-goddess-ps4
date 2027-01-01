# fix05 — helper agent-39: production movie-command routing (EventRouter → MoviePresentationService → single VideoService) + original vs port checks

## Summary

Helper slice for owner agent-44 on `fix05` (branch `agent-39/help-fix05`, based on `origin/agent-44/fix05` = `58eb89f8`).

Before this slice the `RuntimeEngine` story path decoded EventScript scripts and dispatched every `OutputEvent` into an `EventRouter` that had **no** `PresentationService` / `DialogueService` installed. Every recovered movie command and movie wait was therefore counted unrouted and never reached the `VideoService`; additionally `runStoryScript` used the default `ScriptRunPolicy` (`auto_resume_external = true`), so `WaitFullscreenMovie` was silently resumed inside the same VM run without waiting for the movie.

This branch delivers the missing production routing:

* `MoviePresentationService` (`src/ps4_app/movie_presentation_service.{h,cpp}`) implements `PresentationService` for the recovered `Movie` commands and `DialogueService` for the recovered movie waits, driving the engine's single `VideoService` (or the shared `VideoService` injected through `RuntimeEngineConfig::shared_video_service` / `shared_video_preload`).
* A default-true capability filter (`accepts_presentation_event` / `accepts_dialogue_event`) on the router service interfaces so a partial service truthfully leaves events it does not implement counted as **unrouted** (no fake routing credit).
* `RuntimeEngine` wiring: installs the movie service as presentation + dialogue consumer when story runtime is enabled, ticks it each frame after the video update, resumes the suspended VM only for `wait_fullscreen_movie`, and exposes movie/wait/router counters in `RuntimeEngineStatus`.
* New host test `tests/ps4_app/test_movie_command_routing.cpp` (target `dg_ps4_movie_command_routing_tests`): router capability truthfulness, the 11 recovered comic movie data-asset aliases, deterministic synthetic state machine, and env-gated real original movie decode (OpenH264) through three recovered story scripts.

Original-vs-port comparison on real shipped movies: `T_FAM_RULE_CUTIN.mp4`, `T_PRERENDER_TOILET_STAIRS_DEATH.mp4`, `T_SPECIALART_000.mp4` decoded frame-for-frame (42, 270 and 144 frames, all uploaded to the framesink; hashes below) with the recovered script event sequences. All host checks pass. PS4 console/Orbis execution of this slice is **PENDING/BLOCKED** (no Orbis toolchain on this host, see Handoff).

## Findings

Confirmed against the original game artifacts (`C:\dgps4-cache\original` extraction, carved originals under `C:\dgps4-a39\work\a39_originals`):

1. **Recovered movie-command inventory (story bundle, 126 scripts, 3235 events).** 74 movie-command nodes in total: `PlayMovie` 13, `PlayFullscreenMovie` 9, `WaitFullscreenMovie` 4, `HideFullscreenMovie` 3, `PlaySkillMovie` 2, `PreloadMovie` 2, `WaitMovieTime` 2, `StopMovie` 1, `PauseMovie` 1. Category table mapping: `preload_movie`, `play_movie`, `play_fullscreen_movie`, `play_skill_movie`, `stop_movie`, `pause_movie`, `hide_fullscreen_movie` → category `movie` (PresentationService); `wait_fullscreen_movie`, `wait_movie_time` → category `wait` (DialogueService).
2. **Payload references.** All 21 distinct movie payload refs are either direct UE paths `/Game/Bacchus/Movie/<Category>/<Name>.<Name>` (9) or the 11 comic movie data assets `/Game/Bacchus/Art/UI/Comic/Movie/DA_ComicMovie_<X>.DA_ComicMovie_<X>` (12 refs across `EV010_090`×4, `SpecialArt000`×3, `Corrido`/`PukeyCorrido`/`SpecialArt030`×2, 8 others×1). The 11 aliases were resolved from the recovered `FamAnimationData.MediaSource` fields in `analysis/gameplay/extracted/ui/comic_movies.json` (sha256 `0f487b3c9ab79b87b5c2295e1cabb87e3c93c34e041f59b46a049b7b09242ed6`), embedded in the service. `MovieCatalog::find` already resolves the direct UE object paths.
3. **VM wait semantics.** `WaitFullscreenMovie` is an external wait: the VM enters `WaitingExternal` (`wait_reason() == "wait_fullscreen_movie"`) only after the event sink returns, so the service never resolves it synchronously; it arms a pending wait and resolves it from `tick()` once the active fullscreen movie has ended (or immediately on the next tick if nothing is playing). `WaitMovieTime` is already owned by the recovered VM handler (`handle_wait_seconds` arms its own `Seconds` timer and resumes on `step(dt)`), so the service accepts and counts it only. Other recovered external waits (`wait_pick_key_items`, `wait_select_glass`, `wait_camera_fade`, `wait_event`) have no production handler yet and now truthfully suspend the VM; `resume_story_after_movie_wait()` is a no-op unless `wait_reason() == "wait_fullscreen_movie"`.
4. **KeepOnEnd.** `play_fullscreen_movie` payload `keep_on_end` is honoured: `true` keeps the final decoded frame held (`VideoService::Ended`, no auto stop) until `HideFullscreenMovie`/`StopMovie`/new play releases it; `false` (or absent) auto-stops the movie on the tick that observes `Ended`, releasing the texture and returning to `Idle`.
5. **Truthful routing gap (confirmed before fix).** With `RuntimeEngine` as shipped on `58eb89f8`, `story_router_unrouted_events` absorbed all movie/wait events; a `PlayFullscreenMovie` script completed without starting any video (`movie_*` fields did not exist) and `WaitFullscreenMovie` was auto-resumed by `ScriptRunPolicy`.
6. **Single video slot.** `VideoService` owns one player/texture, so a new `preload_movie`/`play_*` replaces the previous movie and clears the tracked fullscreen state. Concurrent preload of movie A while movie B plays is not supported by this slice (matches the single fullscreen-movie layer of the original flow; a preload cache would be a separate change in `VideoService`).
7. **Shared vs owned video ticking.** `RuntimeEngine::FrameStepper::tick` only advances `owned_video_service`; when a test injects `shared_video_service`, the caller ticks the shared service (`service.update(dt)`) and the engine ticks the movie service (`engine.tick(dt)`). This matches the existing boot-logo shared-service contract and is how the real-movie test drives playback.

## Changes

All changes are on `agent-39/help-fix05` on top of `58eb89f8`; no original game media is committed.

* `src/event_runtime/include/dg/event_runtime/event_router.hpp`
  * `DialogueService::accepts_dialogue_event(const story::OutputEvent&) const` (virtual, default `true`).
  * `PresentationService::accepts_presentation_event(RouteCategory, const story::OutputEvent&) const` (virtual, default `true`).
* `src/event_runtime/src/event_router.cpp`
  * `EventRouter::dispatch` now calls `mark_unrouted()` when the target service is null **or** rejects the event via the capability filter; recording/mock services are unchanged (default `true`), `dg_event_runtime_tests` 91 tests still pass.
* `src/ps4_app/movie_presentation_service.h` / `.cpp` (new, 14316 B `.cpp`)
  * `MoviePresentationService : PresentationService, DialogueService` with `MovieCommandStats` counters (per-kind counts, preload/play/pause/stop counters, `fullscreen_movies_ended`, waits armed/resolved/after-playback/immediately, `last_movie_request`, `last_movie_key`, `last_error`).
  * Accepted kinds exactly: `preload_movie`, `play_movie`, `play_fullscreen_movie`, `play_skill_movie`, `stop_movie`, `pause_movie`, `hide_fullscreen_movie` (Presentation/Movie) and `wait_fullscreen_movie`, `wait_movie_time` (Dialogue/Wait). Everything else returns `false` from the capability filter.
  * `resolveComicMovieSource()` / `resolveMovieKey()`: 11-entry embedded comic alias table + direct-path passthrough.
  * `tick(double)`: observes video `Ended`/`Idle`/`Error`, auto-stops non-KeepOnEnd fullscreen movies, resolves a pending `wait_fullscreen_movie` via `resume_external_` callback.
  * `setResumeExternalCallback()`, `stats()`, `waitPending()`, `fullscreenMovieActive()`, `lastMovieKey()`.
  * `stop`/`hide_fullscreen_movie` release the player from Ready/Playing/Paused/Fading*/Ended (only Idle/Error are left alone), including a held KeepOnEnd final frame.
* `src/ps4_app/runtime_engine.h` / `.cpp`
  * New `RuntimeEngineStatus` fields: `story_scripts_finished`, `story_router_routed_events`, `story_router_unrouted_events`, `story_waiting_external`, `story_wait_reason`, `story_movie_wait_resumes`, `movie_routing_enabled`, `movie_commands_handled`, `movie_play_commands`, `movie_preloads_ok`, `movie_plays_started`, `movie_play_failures`, `movie_stops`, `movie_pauses`, `movie_waits_armed`, `movie_waits_resolved`, `movie_wait_pending`, `movie_fullscreen_active`, `movie_last_key`, `movie_last_error`. `story_events_routed` is kept as the total VM events dispatched (lifecycle and control included); the new `story_router_*` fields mirror `EventRouter::stats()`.
  * `initialize()`: creates `MoviePresentationService(video_service, config.shared_video_preload)` when `config.enable_story && event_router && story_vm`, wires it as presentation + dialogue service, callback → `resume_story_after_movie_wait()`, sets `status.movie_routing_enabled = true`.
  * `FrameStepper::tick`: `movie_service->tick(dt)` then `sync_story_router_status()` after the video update.
  * `teardown_modules()` resets `event_router` before `movie_service`.
  * `story_run_policy()`: sets `auto_resume_external = false`; `run_story_script` now uses it and updates `story_scripts_finished` + router status.
  * `resume_story_after_movie_wait()`: only when `WaitingExternal` and `wait_reason() == "wait_fullscreen_movie"`; calls `resume_external()`, `drive_vm_to_completion(*story_vm, story_run_policy())`, increments `story_movie_wait_resumes`, updates counters/errors.
* `src/ps4_app/CMakeLists.txt`: adds `movie_presentation_service.cpp` to `dg_ps4_app`.
* `tests/ps4_app/test_movie_command_routing.cpp` (new, 41265 B) + `tests/ps4_app/CMakeLists.txt` target `dg_ps4_movie_command_routing_tests` (links `dg_ps4_app dg_ui dg_warnings`, `-Wall -Wextra -Wpedantic -Werror`, registered with `add_test` when `NOT DG_TARGET_PS4`, compile definition `DG_MOVIE_ROUTING_TEST_REPO_ROOT`), listed in root `CMakeLists.txt` `_dg_required_targets`.

## Verification

Host toolchain: MinGW-w64 g++ 14.2.0 (`C:/mingw64/bin/g++.exe`), CMake 3.31.6, Ninja, Windows host. Build dir `C:\dgps4-a39\work\a39_build_host` configured `Release`, `-DDG_VIDEO_ENABLE_OPENH264=ON -DDG_OPENH264_INCLUDE_DIR=C:/dgps4-a39/work/a39_libs/openh264-652bdb7719f30b52b08e506645a7322ff1b2cc6f -DDG_OPENH264_LIBRARY=C:/dgps4-a39/work/a39_libs/out_host_oh264/libdg_openh264.a -DDG_VIDEO_ENABLE_AAC=ON -DDG_AAC_INCLUDE_DIR=C:/dgps4-a39/work/a39_libs/fdk-aac-2.0.3 -DDG_AAC_LIBRARY=C:/dgps4-a39/work/a39_libs/out_host_aac/libdg_aac.a`.

Commands:

```powershell
cd C:\dgps4-a39\work\a39_build_host
$env:PATH="C:\mingw64\bin;C:\Program Files\CMake\bin;$env:PATH"
ninja dg_ps4_movie_command_routing_tests dg_ps4_runtime_engine_tests dg_ps4_boot_logo_video_tests dg_ps4_entry_real_flow_tests dg_ps4_app_tests dg_ps4_state_telemetry_tests dg_event_runtime_tests
$env:DG_VIDEO_ORIGINAL_DIR='C:\dgps4-a39\work\a39_originals'
.\bin\dg_ps4_movie_command_routing_tests.exe
.\bin\dg_ps4_boot_logo_video_tests.exe
.\bin\dg_ps4_runtime_engine_tests.exe
.\bin\dg_ps4_entry_real_flow_tests.exe
.\bin\dg_ps4_app_tests.exe
.\bin\dg_ps4_state_telemetry_tests.exe
.\bin\dg_event_runtime_tests.exe
```

Build: clean, no warnings (`ninja` exit 0).

### New test — `dg_ps4_movie_command_routing_tests.exe` (rc=0, PASS checks=799)

```text
[test] EventRouter movie/wait capability filter keeps other events truthfully unrouted
[test] comic movie data-asset aliases match recovered comic_movies.json
comic-alias: checked=11 json_sha256=0f487b3c9ab79b87b5c2295e1cabb87e3c93c34e041f59b46a049b7b09242ed6
[test] MoviePresentationService state machine over synthetic 10-frame movie
synthetic: fullscreen_wait steps=10 presented=10 uploads=10 stops=1
[test] real original movie decode through recovered scripts (OpenH264 + VideoService + RuntimeEngine)
real-movies: source=Fam/T_FAM_RULE_CUTIN.mp4 bytes=653707 sha256=0e528c17f39fa6115fa473a7fffd34d618ccd53f2f9773d437017833639cf604 -> app0/movies/movie_51.mp4
real-movies: source=Event/T_PRERENDER_TOILET_STAIRS_DEATH.mp4 bytes=15337586 sha256=8733676c27c298157aeb5bddfc187e2f9527c8e78ef9cf5594f187418ce34ba7 -> app0/movies/movie_09.mp4
real-movies: source=Event/T_SPECIALART_000.mp4 bytes=6974345 sha256=ca2b81125e81fe4c8ab604ffd32568b4ed24588905b48ea0801f65dd875940a7 -> app0/movies/movie_10.mp4
real-movies: script=CS_Battle_FamRule_CutIn key=/Game/Bacchus/Movie/Fam/T_FAM_RULE_CUTIN.T_FAM_RULE_CUTIN ticks=42 presented=42 uploads=42 last_frame=41 ends=1 auto_stops=1
real-movies: script=CS_EVENT_END05_00 key=/Game/Bacchus/Movie/Event/T_PRERENDER_TOILET_STAIRS_DEATH.T_PRERENDER_TOILET_STAIRS_DEATH wait_ticks=270 presented_delta=270 upload_delta=270 uploads_at_resolution=312 last_frame=269 wait_resumes=1 finished=2
real-movies: script=CS_Search_FamRoomDocuments key=/Game/Bacchus/Movie/Event/T_SPECIALART_000 ticks=144 presented_delta=144 last_frame=143 routed_delta=6 unrouted_delta=20
dg_ps4_movie_command_routing_tests: PASS checks=799
```

What the passing checks prove (repo manifest `analysis/video/prepared_movies_manifest.json`: `videosChecked == 85`, catalog 85 entries; originals copied into a temp `/app0/movies/` and removed by `TempDir`):

1. **Router truthfulness.** `play_movie` → routed; `wait_movie_time`, `wait_fullscreen_movie` → routed; `fade_in`, `start_comic`, `dialogue`, `wait_next`, `wait_select_glass` → unrouted with exact counts (`total_events=8`, `typed_command_events=8`, `routed_events=3`, `unrouted_events=5`, `unrouted_by_category`: fade 1, comic 1, dialogue 1, wait 2; `unhandled_kinds` contains each rejected kind, not the accepted ones). Legacy `RecordingPresentationService`/`RecordingDialogueService` keep routed=2, unrouted=0 (default-true).
2. **Comic aliases.** For each of the 11 assets in `comic_movies.json` the test checks the JSON sha256, then `resolveComicMovieSource` for full object path, package path and bare `DA_ComicMovie_*` name, plus `resolveMovieKey`; direct `/Game/Bacchus/Movie/...` passes through unchanged; unknown comic asset returns empty and `resolveMovieKey` leaves it unchanged; empty returns empty.
3. **Synthetic state machine** (fake PS4 decode hook, 8×8 10 fps synthetic 10-frame `.dgfv`, `MemoryFrameUploader`):
   * `PlayFullscreenMovie` + `WaitFullscreenMovie`: video Playing, `preloads_ok=1`, `plays_started=1`, resume callback not fired while playing, resolves on tick after frame 10 (`waits_resolved_after_playback=1`, `waits_resolved_immediately=0`, `fullscreen_movies_ended=1`, `stops=1`, video Idle, `ends=1`, `framesPresented == uploadCount == 10`, `lastFrameIndex=9`).
   * `PlayMovie` → `PauseMovie` (video Paused, frame index and `framesPresented` frozen over 5 subsequent ticks, `pauses=1`) → `StopMovie` (Idle, `stops=1`, `fullscreen_movies_ended=0`); missing movie key → `VideoServiceState::Error`, `play_failures=1`, `last_error` contains `preload failed` and `T_MISSING`; empty movie payload → `last_error` contains `no movie reference`; `wait_movie_time` accepted/counted without touching video.
   * `PlayFullscreenMovie` with `keep_on_end=true` + wait → after end `Ended`, `stops=0`, held frame; `HideFullscreenMovie` → Idle, `stops=1`.
   * `WaitFullscreenMovie` with nothing playing (null video service) → `waits_armed=1`, resolves on next tick with `waits_resolved_immediately=1`.
   * `PreloadMovie` → Ready (`preload_requests=1`, `preloads_ok=1`, `plays_started=0`); `PlayMovie` → Playing (`preload_requests=2`, `preloads_ok=2`); natural end of non-fullscreen movie holds `Ended` (`fullscreen_movies_ended=0`, `stops=0`); `StopMovie` releases to Idle (`stops=1`).
4. **Real original decode via recovered scripts** (backend `ps4-openh264-software-decode`, `AudioSyncMode::None`, `MemoryFrameUploader`; manifest `videosChecked=85`, `video_movie_count=85`):
   * `CS_Battle_FamRule_CutIn`: `play_fullscreen_movie` payload `/Game/Bacchus/Movie/Fam/T_FAM_RULE_CUTIN.T_FAM_RULE_CUTIN`; info 1920×1080, 24 fps, 42 frames, duration 1.75 s, no audio; script finishes immediately, video Playing; 42 engine ticks at 1/24 s until auto-stop; `ends=1`, `framesPresented == uploadCount == 42`, `lastFrameIndex=41`, `uploadFailures=0`, video Idle, `movie_fullscreen_active` true→false, `story_scripts_finished=1`, router routed=1/unrouted=0.
   * `CS_EVENT_END05_00`: recovered event order before the wait is `dialogue` (1), `play_fullscreen_movie`, `wait` (control), `play_se` (audio), `wait_fullscreen_movie`; after `runStoryScript` the VM is suspended (`story_waiting_external=true`, `story_wait_reason="wait_fullscreen_movie"`, `movie_wait_pending=true`, `story_movie_wait_resumes=0`), video Playing (`T_PRERENDER_TOILET_STAIRS_DEATH` 1920×1080, 30 fps, 270 frames, duration 9.0 s, has audio), router delta: routed +3 (`play_fullscreen_movie`, `play_se`, `wait_fullscreen_movie`), unrouted +1 (`dialogue`). Ticked at 1/30 s: the wait resolves only after all 270 frames were uploaded (`uploads_at_resolution = 312 = 42 + 270`, `wait_ticks=270`), never before the movie end; then `story_movie_wait_resumes=1`, `movie_waits_resolved=1`, `waits_armed` total 1, `movie_stops=2` (auto-stop), fullscreen inactive, `story_scripts_finished=2`, video Idle, `ends=2`, `framesPresented == uploadCount`, `lastFrameIndex=269`, script finished with no error.
   * `CS_Search_FamRoomDocuments`: `play_movie` payload `DA_ComicMovie_SpecialArt000` resolved to `/Game/Bacchus/Movie/Event/T_SPECIALART_000`, plays `T_SPECIALART_000.mp4` (1920×1080, 24 fps, 144 frames, has audio); no external wait, script finished; 144 ticks → natural `Ended` held (`movie_stops` stays 2), `lastFrameIndex=143`, `framesPresented` delta 144; router delta routed +1 (`play_movie`), unrouted +20 (the script's comic/dialogue/fade/wait/audio-free presentation events stay truthfully unrouted). `story_scripts_finished=3`, `movie_play_commands=3`, `movie_plays_started=3`, `movie_preloads_ok=3`, `movie_play_failures=0`.
   * `engine.shutdown()` releases the service: `!initialized()`, `videoService()==nullptr`, catalog retained by the caller-owned shared service, `stop()` → Idle.
   * The test skips (exit 0, printed skip line) only when OpenH264 hook is not compiled or `DG_VIDEO_ORIGINAL_DIR`/cache originals are absent; with the env set it ran all checks (799 checks path).

### Regression runs (all rc=0)

| Test binary | Result |
| --- | --- |
| `dg_ps4_runtime_engine_tests.exe` | `dg_ps4_runtime_engine_tests: PASS` |
| `dg_ps4_entry_real_flow_tests.exe` | `dg_ps4_entry_real_flow_tests: PASS` |
| `dg_ps4_app_tests.exe` | `dg_ps4_app_tests: all checks passed` |
| `dg_ps4_state_telemetry_tests.exe` | `dg_ps4_state_telemetry_tests: all checks passed` |
| `dg_event_runtime_tests.exe` | `[==========] 91 test(s) run, 0 failed` |
| `dg_ps4_boot_logo_video_tests.exe` (real logo) | `dg_ps4_boot_logo_video_tests: PASS checks=168` |

Boot-logo detail: `backend=ps4-openh264-software-decode video=1920x1080 fps=24 frames=973 duration=40.5417 boot_ticks=2482 presented=973 uploads=973 ends=1 elapsed_ms=42032 frame0_rgba_sha256=32731f4b47885d3b4f95968d17193edda666ec8567b95fa53b07fed603ceb2df last_rgba_sha256=d7489c5f92e95426f405806b89a221d798c8dd31992b20de26caf7a97789fc99`.

Note on `story_run_policy()` (`auto_resume_external=false`): the only pre-existing test calling the public `RuntimeEngine::runStoryScript` is the `CS_Battle_Glass_Selected` test (0 external waits, 5 events), so it is unaffected; confirmed by the passing runs above. Any caller relying on the old silent auto-resume of `wait_fullscreen_movie` is now intentionally changed to a real wait that the movie service resolves.

## Handoff / Next steps

For owner agent-44 (integration on `agent-44/fix05`):

* This slice is independent of the audio/build/presentation fixes from a43/a33/a47/a42/a50/a10. It depends only on the existing `VideoService` API (`preload`, `play`, `pause`, `stop`, `update`, `state`, `lastError`, `stats`, `player`, `durationSeconds`, `hasAudioTrack`) and `EventRouter` service setters; when a33's boot-video/openWithCallback or a43's path-based audio source lands, `MoviePresentationService` only calls `VideoService` public API so it composes unchanged. One integration point to watch: `VideoService::preload(key, error)` for audio-bearing movies (T_PRERENDER_TOILET_STAIRS_DEATH, T_SPECIALART_000) requires the audio decoder/stream path from a43/a42/a47 to be compiled in; the test used `AudioSyncMode::None` and verified the video frames and `hasAudioTrack()==true`.
* `event_router.hpp/.cpp` capability-filter change is backward-compatible (default-true virtual); if another helper also touched `EventRouter` or `RuntimeEngineStatus`, merge the `runtime_engine.h` field block carefully (new fields appended after `story_events_routed`; `story_events_routed` semantics preserved as total events dispatched).
* If `main` later adds a production presenter for non-movie presentation events (fade/comic/ui/animation), it can either chain services or the router can choose the first accepting service; currently `RuntimeEngine` installs only the movie service, so those events remain `unrouted` (which is the truthful state today).

Remaining gaps / next probes (not in this slice):

* **External waits other than movies:** `wait_pick_key_items`, `wait_select_glass`, `wait_camera_fade`, `wait_event` now suspend the VM truthfully (no longer auto-resumed) but have no production resolver; a script that reaches them will stay `WaitingExternal` until gameplay/input/camera services call `resume_external`. Next: add per-wait resolvers or a `RuntimeEngine` gameplay bridge.
* **Preload cache:** a single `VideoService` holds one movie; a `preload_movie` for movie B while movie A plays swaps the slot. If the original preloads a next comic while a fullscreen movie plays (check `CS_EVENT_END03_00` order: PlayMovie×3, WaitMovieTime×2, PauseMovie, PreloadMovie PukeyCorrido), a small decoded-stream/ready-slot cache in `VideoService` or service is needed; current handling clears the previous fullscreen tracking on the new preload.
* **Audio playback:** this service calls `VideoService::preload`/`play`; actual audio output on host/PS4 for these movies depends on the a43/a42/a47 AAC/`AudioOut` path and is covered by those helper slices, not re-verified here beyond `hasAudioTrack()`.
* **PS4 console/Orbis verification: PENDING/BLOCKED on agent-39.** No Orbis SDK/toolchain on this RDP; only the host OpenH264 software-decode build was built and run. The production PS4 path still needs the Orbis CI build + console run of the movie scripts (the same test binary/flow is host-only; `NOT DG_TARGET_PS4` guard on `add_test`). Provide console evidence (frames presented from real original movies, no crash) before claiming console PASS.
* **Original runtime comparison:** original Windows shipping build runtime capture of the same three scripts (movie start/end timing, audio presence) was not run here (no interactive original runtime capture); the port numbers are compared against the recovered cooked manifest metadata (85 videos, frame counts/fps/duration/audio flags) and original file hashes, not against captured original-playback timestamps. A capture of original playback timing for `CS_EVENT_END05_00` (9.0 s @30fps, 270 frames) would close that gap.

---

# Round 2 (helper agent-39): GNM device texture lifetime across the production overlay frame boundary

**Base:** `origin/agent-44/fix05` @ `5659cee6` (owner fix05 delivery). **Branch:** `agent-39/help-fix05`.
**Scope:** `src/render/ps4/ps4_gnm_backend.cpp` + regression tests in `tests/render/test_ps4_gnm_backend.cpp` and `tests/render/test_ps4_video_presenter.cpp`. Does not touch `ps4_video_presenter.{h,cpp}`, `video_service.*`, `movie_presentation_service.*`, `ps4_gnm_device_ps4.cpp` or `runtime_engine.*`.

## Summary

Found and fixed a GPU use-after-free / direct-memory-release hazard in the production PS4 presentation path: the GNM backend destroyed device textures immediately in `destroyTexture()`, even while a GNM frame was open with `GnmTexture` descriptors already copied into the command buffer, and even when submitted flips were still in flight. The production frame order runs the overlay callback (`RuntimeEngine::tick` -> `MoviePresentationService::tick`) **after** the movie draw and **before** `endFrame`, so a fullscreen movie that ends with `KeepOnEnd=false` (or a resumed script that emits `StopMovie`/`Play*Movie`) calls `Ps4VideoPresenter::onVideoClosed()` -> `Renderer::destroyTexture()` -> `sceGnmDirectMemoryRelease()` mid-frame. The fix defers only the **device** release in `Ps4GnmBackend` until `kGnmTextureRetireFrameLag = 2` further frames have been submitted successfully (or `shutdown()`/destructor), while keeping the logical handle erase, `stats().live_textures` and `stats().texture_destroys` semantics unchanged. No presenter or `VideoService` code changes were needed, so all existing presenter/presentation/boot-logo parity tests pass unmodified.

Console/PS4 hardware verification of the real flip timing remains **PENDING** (no PS4 hardware on this RDP); the backend logic is host-tested through `FakeGnmDevice` and the production call path is reproduced by a presenter re-entrancy regression test.

## Findings

1. **Production frame order (confirmed in source on `5659cee6`).**
   * `src/ps4_app/ps4_runtime_ports.cpp` `stepFrame` and `src/ps4_app/ps4_video_presentation.cpp`: `Ps4VideoPresentation::tick(dt, overlay)` calls `service_->update(dt)` (decode/uploads) and then `presenter_->present(request, overlay)`.
   * `src/render/ps4/ps4_video_presenter.cpp` `present()` (L248-560): `beginFrame` -> movie `drawRect(texture_)` -> builds `Ps4VideoPresentContext` -> `overlay(*renderer_, context, &overlayError)` (L518) -> `renderer_->endFrame()` (L541). The overlay is called while the frame is open.
   * `src/ps4_app/ps4_entry.cpp` `RuntimeEntryBridge::handlePortsOverlay` calls `engine->tick(dt)` inside the overlay callback. `RuntimeEngine::Impl::tick` -> `FrameStepper::tick` -> `movie_service->tick(dt)`; when a fullscreen movie ends with `KeepOnEnd=false` (or a resumed VM script emits `StopMovie`/`Play*Movie`), `MoviePresentationService` calls `VideoService::stop()`/`preload()` -> `VideoPlayer::close()` -> `uploader_->onVideoClosed()` -> `Ps4VideoPresenter::onVideoClosed()` (L150-175) -> `renderer_->destroyTexture(texture_)`.
   * `present()` after the overlay callback only reads `frameFailed`/`lastError_` and calls `endFrame`; state reset in `onVideoClosed()` is therefore safe for the current frame.
2. **What the old backend did (confirmed on `5659cee6`).**
   * `Ps4GnmBackend::destroyTexture` called `device_->destroyTexture(handle)` immediately, then erased the map entry.
   * `Ps4GnmDevicePs4::destroyTexture` (`src/render/ps4/ps4_gnm_device_ps4.cpp` L549) calls `release_texture_resource` -> `release_direct` -> `sceGnmDirectMemoryRelease` immediately.
   * `Ps4GnmDevicePs4::draw` (L625) copies the live `GnmTexture` (`psdesc->tex = *texture`) into the DCB via `sceGnmCmdAllocInside`; the GPU samples that direct-memory address when the DCB executes after `endFrame` submits it. Releasing the direct memory mid-frame (or between frames while prior flips are still pending) leaves the DCB/GPU referencing freed direct memory (UAF / GPU fault / corrupt movie frames).
   * The hazard existed both inside an open frame (production overlay path) and between frames: `Ps4GnmDevicePs4::endFrame` submits and flips asynchronously; `GnmFlipQueueState` (`src/render/ps4/ps4_gnm_device.h`) allows `max_pending_flips` 1..2 unretired flips with 3 buffers, so a texture drawn by the last submitted frame may still be sampled by the GPU when `upload()` recreates a texture on a movie size change or a `stop()` happens right after `endFrame`.
3. **Drain bound used for deferral.** `endFrame` waits while `pending_flips() > max_pending_flips` (`needs_flip_wait()` in `ps4_gnm_device.h`). With `max_pending_flips` in 1..2, after a successful `endFrame` for submitted frame `N`, at most `max_pending_flips` flips remain and FIFO flip completion guarantees frame `N-2`'s flip has completed. Therefore a texture last used by submitted frame `S` is safe to release only after successful `endFrame` of frame `S+2` (`kGnmTextureRetireFrameLag = 2`). `Ps4GnmDevicePs4::shutdown` already waits for all flips (`wait_all_flips_best_effort`), so releasing all retired handles just before `device_->shutdown()` is safe.
4. **No presenter changes required.** Presenter stats/tests expect `live_textures`/`destroyTexture` results immediately; erasing the logical record immediately in the backend and only deferring the device call preserves every existing presenter/presentation assertion. A renderer-capable capture (`supports_capture=false` on GNM) is not affected.

## Changes

* `src/render/ps4/ps4_gnm_backend.cpp` (L193-227, L275-286, L330, L346-355, L387, L480-501, L569-579, L620-628, L669-700):
  * `TextureRecord::last_use_serial` (`std::uint64_t`, 0 = never drawn), updated to `submitted_frames_ + 1` on every successful `drawTriangles` that references the texture (the open frame's future submitted-frame serial; conservative if `endFrame` later fails).
  * `RetiredTexture { device_handle, release_after_frame }` + `kGnmTextureRetireFrameLag = 2` with the production overlay-order / flip-queue rationale comment.
  * `Ps4GnmBackend::destroyTexture`: erases the logical record and increments `stats_.texture_destroys` immediately. Never-drawn textures (`last_use_serial == 0`) still call `device_->destroyTexture` immediately (preserves the historical contract used by presenter size changes and existing tests). Drawn textures are pushed to `retired_textures_` with `release_after_frame = last_use_serial + 2`.
  * `endFrame` success path: increments `submitted_frames_` alongside `stats_.frame_index`, then `release_retired_textures()` destroys every retired handle whose `release_after_frame <= submitted_frames_` via `device_->destroyTexture`. Failed device `endFrame` does not advance `submitted_frames_` and does not release retired handles.
  * `shutdown()`: `release_retired_textures(true)` releases all retired handles through the device **before** `device_->shutdown()`, then clears state; destructor releases any remaining retired handles before `device_` is destroyed. Failed-resize device teardown clears retired handles without calling into the torn-down device (device shutdown owns its resources). `resize()` success keeps retired handles pending (device resize preserves textures and waits flips).
  * `stats().live_textures` still reflects `textures_.size()` only; `updateTexture`/`drawTriangles` on a destroyed `TextureId` still reject with `invalid texture handle`.
* `tests/render/test_ps4_gnm_backend.cpp` (`test_gnm_texture_retirement_lifetime`, registered in `main`): new regression function over 7 textures (`0x100`-`0x106`), 6 cases:
  * `FakeGnmDevice` gains `destroy_texture_calls_in_frame`, `destroy_texture_calls_after_shutdown`, `destroyed_handles` to observe device-side lifetime without changing existing fake behavior/fields.
  * Case A: draw then `destroyTexture` inside the open frame -> logical `live_textures` 0 / `texture_destroys` 1 immediately, device destroy call count 0, device texture still allocated, handle rejected for further draws; released only after the 3rd `endFrame` (last-use frame 1 + 2).
  * Case B: destroy between frames after last use -> release after exactly 2 further successful frames.
  * Case C: a failed `endFrame` does not count toward retirement; release still occurs after frames 8 and 9 (`stats().frame_index` stays 7 on the failure).
  * Case D: destroy mid-frame on a texture not drawn in the current frame but sampled by the previous submitted frame -> not released while frame open, released after frame 12.
  * Case E: repeated draws refresh `last_use_serial`; double destroy rejected; release count/timing exact.
  * Case F: `resize` keeps retired handles; `shutdown()` calls device `destroyTexture` for all retired handles **before** device `shutdown()` (`destroy_texture_calls_after_shutdown == 0`), in handle order; final `destroy_texture_calls_in_frame == 0` across the whole test.
* `tests/render/test_ps4_video_presenter.cpp` (`test_overlay_closes_movie_reentrant`, registered in `main`): 28 new checks. Drives a configured presenter over the real `Renderer` frame flow (software backend): overlay callback asserts `r.inFrame()` and `ctx.movieVisible`, calls `presenter.onVideoClosed()` mid-frame (the production `MoviePresentationService`/`VideoPlayer::close()` pattern), then verifies `present()` still completes `endFrame` (`frame_index == 1`, not in frame), stats (`overlayCalls=1`, `movieDraws=1`, `closedCalls=1`, `textureDestroys=1`, `presents=1`, `presentFailures=0`, `endFailures=0`), closed state visible to the next tick, and the next `present()` completes frame 2 with `movieSkips=1` and zero live textures.
* `reports/evidence/fix05/agent39-r2/*.log`: captured host run logs for the 15 test binaries below (text only, no game media).
* No changes to `src/render/ps4/ps4_video_presenter.{h,cpp}`, `src/render/ps4/ps4_gnm_device_ps4.cpp`, `src/ps4_app/**` or `src/video/**`.

## Verification

Host: Windows, MinGW-w64 g++ 14.2.0, CMake/Ninja, `Release`, `-DDG_BUILD_TESTS=ON -DDG_VIDEO_ENABLE_FFMPEG=OFF -DDG_VIDEO_ENABLE_OPENH264=ON` (pinned v2.6.0 host lib sha256 `a3fe5980000321662d3c3baabe3454ca992315cf4fad069473d7c31115fa0c73`) `-DDG_VIDEO_ENABLE_AAC=ON` (FDK-AAC v2.0.3 host lib sha256 `0e28f4d5e7c3b96d1f4c2c5711f9449bcdad4d384961897ca4a7a973695ffb2e`), worktree `C:\dgps4-a39\work\a39_r2` at base `5659cee6`. Real originals from `DG_VIDEO_ORIGINAL_DIR=C:/dgps4-cache/analysis/video/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Movie` (85 extracted MP4s, 484,012,981 B); no ffmpeg/ffprobe or prepared uniform720 pack on this RDP, so parity golden/PCM checks that require those stay skipped exactly as in the base logs.

Commands:

```powershell
cd C:\dgps4-a39\work\a39_r2
ninja -C build dg_ps4_gnm_tests dg_ps4_video_presenter_tests dg_render_tests dg_software_backend_parity_tests dg_ps4_video_presentation_tests dg_movie_audio_playback_tests dg_ps4_boot_logo_present_tests dg_ps4_movie_command_routing_tests dg_boot_logo_av_integration_tests dg_fix05_av_parity_tests dg_ps4_boot_logo_present_tests dg_ps4_entry_real_flow_tests dg_ps4_runtime_entry_flow_tests dg_ps4_app_tests dg_ps4_runtime_engine_tests dg_ps4_runtime_real_flow_tests dg_runtime_tests
$env:DG_VIDEO_ORIGINAL_DIR='C:/dgps4-cache/analysis/video/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Movie'
.\build\bin\dg_ps4_gnm_tests.exe
.\build\bin\dg_ps4_video_presenter_tests.exe
...
```

Build: clean (`ninja` exit 0; `ps4_gnm_backend.cpp` compiled with `-Wall -Wextra -Wpedantic -std=c++20` with no warnings from the changed code).

| Test binary | Result (log in `reports/evidence/fix05/agent39-r2/`) |
| --- | --- |
| `dg_ps4_gnm_tests.exe` | `Summary: 636 checks, 0 failures` / `[PASS] dg_ps4_gnm_tests` (includes the new `test_gnm_texture_retirement_lifetime`: 7 textures, 6 cases) |
| `dg_ps4_video_presenter_tests.exe` | `Summary: 735 checks, 0 failures` / `[PASS] dg_ps4_video_presenter_tests` (was 707; +28) |
| `dg_render_tests.exe` | `Summary: 468 checks, 0 failures` / `[PASS] dg_render_tests` |
| `dg_software_backend_parity_tests.exe` | `software_backend_parity checks=825 failures=0` / `[PASS]` |
| `dg_ps4_video_presentation_tests.exe` | `Summary: 683 checks, 0 failures` / `[PASS]` |
| `dg_movie_audio_playback_tests.exe` | `playback_prepared: skipped (DG_VIDEO_MOVIE_DIR not set)`; `playback_originals: logo frames=1946000 grains=7602 sha256=ca3949c3314757d852d583cf57f9c8bd7276e61bba0c37920c0420dfcc2b7ecc`; `checks=9721 failures=0` |
| `dg_ps4_boot_logo_present_tests.exe` | `dg_ps4_boot_logo_present_tests: PASS checks=126` (real 1920x1080 OpenH264 boot logo: 973 frames, 2433 presents, 1 texture destroy, pass; no log saved in evidence dir) |
| `dg_ps4_movie_command_routing_tests.exe` | `dg_ps4_movie_command_routing_tests: PASS checks=799` with real originals (42/270/144 frames, real EventScript routing) — see log |
| `dg_boot_logo_av_integration_tests.exe` | `dg_boot_logo_av_integration_tests: PASS checks=772` (real boot logos EN/JP/SC, movie_00 B-frame, movie_51 no audio) — see log |
| `dg_fix05_av_parity_tests.exe` | `dg_fix05_av_parity_tests: PASS checks=730 failures=0` (goldens skipped: `DG_FIX05_AV_PARITY_DIR` not set) — see log |
| `dg_ps4_entry_real_flow_tests.exe` | `dg_ps4_entry_real_flow_tests: PASS ...` |
| `dg_ps4_runtime_entry_flow_tests.exe` | `dg_ps4_runtime_entry_flow_tests: PASS ...` |
| `dg_ps4_app_tests.exe` | `dg_ps4_app_tests: all checks passed` |
| `dg_ps4_runtime_engine_tests.exe` | `dg_ps4_runtime_engine_tests: PASS` |
| `dg_ps4_runtime_real_flow_tests.exe` | `dg_ps4_runtime_real_flow_tests: all checks passed` |
| `dg_runtime_tests.exe` | `ALL TESTS PASSED` |

What the new tests prove and what they do not:

* Proven on host: (a) no device texture release is ever issued while a frame is active, even when the production overlay callback closes the movie mid-frame; (b) a texture sampled by frame `S` is released only after successful `endFrame` of `S+2` (with `max_pending_flips` 1..2 semantics per `GnmFlipQueueState`); (c) failed `endFrame` does not retire a frame; (d) never-drawn textures keep immediate release; (e) `shutdown()` flushes retired handles before device shutdown; (f) the presenter tolerates re-entrant `onVideoClosed()` from inside its overlay callback and finishes the current frame; (g) all existing renderer/presenter/video/presentation/boot-logo/A/V parity/routing/runtime host suites pass unchanged on real original media.
* Not proven here: real hardware GNM/videoout flip completion timing and GPU sampling after `sceGnmDirectMemoryRelease` on a PS4 console (console PENDING); the test fake models frame submission counts and in-frame state, not actual GPU execution. No Orbis build was run on this RDP (no Orbis SDK); the change is portable C++ in shared `ps4_gnm_backend.cpp`, but the Orbis link/console run must be confirmed by the integrator/CI.

## Handoff / Next steps

* Integrate commit on `agent-39/help-fix05` onto `agent-44/fix05` (child of `5659cee6`): only `src/render/ps4/ps4_gnm_backend.cpp`, `tests/render/test_ps4_gnm_backend.cpp`, `tests/render/test_ps4_video_presenter.cpp`, this report and `reports/evidence/fix05/agent39-r2/` logs. Independent of a59/a11/a12/a14/a1/a41 slices (no overlap with those files).
* PS4 console validation (PENDING): build for Orbis with GNM=ON, run the boot logo (EN/JP/SC) and a fullscreen movie ending with KeepOnEnd=false (e.g. `T_PRERENDER_TOILET_STAIRS_DEATH.mp4` in `CS_EVENT_END05_00`) and a stop/switch path (`CS_Search_FamRoomDocuments`), confirm no GPU fault/crash, no corrupt frames, and record the evidence. If videoout flip semantics differ from `GnmFlipQueueState` on hardware, the single tuning knob is `kGnmTextureRetireFrameLag` (raise to 3 if needed; never below 2 with `max_pending_flips=2`).
* Note for future presenter/renderer work: `Ps4VideoPresenter::onVideoClosed()` resets `lastContext_`; when it runs inside the overlay callback, `lastContext()` after `present()` reflects the closed state rather than the presented frame. This is cosmetic/telemetry-only (the frame itself completed and `stats_` counters are preserved) and was intentionally left unchanged here.
* Memory note: at most one retired texture per recently replaced movie frame is retained for 2 frames (e.g. 8 MB for a 1920x1080 RGBA8 movie); `shutdown()`/destructor releases all.
