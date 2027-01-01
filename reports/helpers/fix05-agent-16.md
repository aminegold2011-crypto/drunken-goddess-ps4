# fix05 — helper agent-16: merge + host verification of agent-39 movie-command routing on the final-integration candidate

## Summary

Helper slice for owner agent-44 on `fix05`. Agent-39's production movie
command routing (`MoviePresentationService` + EventRouter truthful capability
filter + real external movie waits, `6dc34488`) was based on the old owner tip
`58eb89f8` and was **not** part of the leading final-integration candidate
`50a60f91` (owner `58eb89f8` + a50 `9bf32356` FDK-AAC Orbis closure + a33
`d78ed761` boot-logo presentation tick + a43 `a676018f` movie-audio playback
path). Without that routing, recovered story movie commands and
`WaitFullscreenMovie` never reached the single `VideoService`.

This branch delivers the merge of `6dc34488` onto `50a60f91`:

- branch `agent-16/help-fix05`, merge commit **`2883ee6d`**, parents
  `50a60f91d1048e391db64719284f6ea66a3406f2` and
  `6dc344888f2e132354b2a4cd33d91ac6669bfed2` (merge base `58eb89f8`).
- Single conflict: `tests/ps4_app/CMakeLists.txt` (a33
  `dg_ps4_boot_logo_present_tests` block vs a39 `dg_ps4_movie_command_routing_tests`
  block). Resolved by closing a33's `if(NOT DG_TARGET_PS4)` with `endif()` and
  keeping both test targets. No other file conflicted; all a2/a50/a33/a43 code
  and evidence is unchanged (`git diff --stat 50a60f91 2883ee6d` = 11 files,
  1993 insertions, 4 deletions, all from a39's slice plus 2 CMake lines).
- Clean host build with real pinned OpenH264 v2.6.0 + FDK-AAC v2.0.3
  (`FFMPEG=OFF`) and **15 host suites PASS**, including the routing test
  (`dg_ps4_movie_command_routing_tests`: PASS checks=799) on real original
  movies and the full regression set from the final-integration candidate.

## Findings

- **Confirmed (reproduced a39's claim on the merged tree):** with
  `DG_VIDEO_ORIGINAL_DIR` pointing at the 85 extracted originals,
  `dg_ps4_movie_command_routing_tests` ran all sections (no skip) and passed
  799 checks. Real original movies decoded through recovered EventScript
  scripts and the single `VideoService`:
  - `Fam/T_FAM_RULE_CUTIN.mp4` (653,707 B sha256 `0e528c17…9cf604`) via
    `CS_Battle_FamRule_CutIn`: `key=/Game/Bacchus/Movie/Fam/T_FAM_RULE_CUTIN.T_FAM_RULE_CUTIN`,
    `ticks=42 presented=42 uploads=42 last_frame=41 ends=1 auto_stops=1`
    (no-audio movie, 42 frames).
  - `Event/T_PRERENDER_TOILET_STAIRS_DEATH.mp4` (15,337,586 B sha256
    `8733676c…34ba7`) via `CS_EVENT_END05_00`: `wait_ticks=270
    presented_delta=270 upload_delta=270 uploads_at_resolution=312
    last_frame=269 wait_resumes=1 finished=2` — the external
    `WaitFullscreenMovie` really suspends and resolves from `tick()` (was
    silently auto-resumed before a39).
  - `Event/T_SPECIALART_000.mp4` (6,974,345 B sha256 `ca2b8112…40a7`) via
    `CS_Search_FamRoomDocuments`: `ticks=144 presented_delta=144
    last_frame=143 routed_delta=6 unrouted_delta=20`.
  - Comic alias table checked against recovered
    `comic_movies.json` sha256
    `0f487b3c9ab79b87b5c2295e1cabb87e3c93c34e041f59b46a049b7b09242ed6`
    (11 aliases); synthetic 10-frame state machine
    `fullscreen_wait steps=10 presented=10 uploads=10 stops=1`.
- **Reviewed merge semantics (no defect found in the combination):**
  - `RuntimeEngine::Impl::story_run_policy()` sets `auto_resume_external=false`;
    only `wait_fullscreen_movie` is resolved by
    `resume_story_after_movie_wait()` after `story_vm->wait_reason()` check, and
    `event_router`/`dialogue` services point at `movie_service` which drives the
    same shared/owned `VideoService` pointer. `teardown_modules()` resets
    `event_router` before `movie_service`.
  - Compatibility with a43's `MovieAudioPlayback` path: `MoviePresentationService`
    calls `video_->preload(key)` then `video_->play(0.0)`; with
    `VideoServiceConfig::movieAudioEnabled=true` (set by
    `Ps4RuntimePorts` from `config.enable_audio`) `VideoService::preload`
    prepares `MovieAudioPlayback` for audio-bearing movies and `play()` starts
    it. `ps4_entry.cpp` already supplies `shared_video_service` and
    `shared_video_preload = ports.preloadMovie` to `RuntimeEngineConfig`, so the
    merged routing uses the single PS4-owned service.
  - `dg_movie_audio_playback_tests` and `dg_movie_audio_source_tests` on the
    merged tree still produce the exact candidate hashes
    (`logo frames=1946000 sha256=ca3949c3…b7ecc`, prepared FNVs
    `65f1b509c0659983` / `a2d00c698de50b83` / `b0ce52ee0aa98ed8`), so the merge
    does not perturb a43's audio path.
- **Residual / unchanged from candidate (honest):**
  - `dg_ps4_boot_logo_present_tests` still reports
    `service_frames=962 service_dropped=11` (11/973 service frames dropped
    under wall clock) with `presents=2433 movie_skips=0`; the audio-mastered
    clock fix is a48's slice, not changed here.
  - FFmpeg hook remains the intended OFF stub; host build uses
    `DG_VIDEO_ENABLE_FFMPEG=OFF` + real OpenH264/FDK-AAC.
  - **PS4 console/hardware remains PENDING:** no Orbis toolchain or PS4
    hardware on this RDP. The existing a2 Orbis GNM=ON ELF `91a2b605…` covers
    `50a60f91` (without a39 routing); an Orbis GNM=ON rebuild of the merged tip
    `2883ee6d` (adding `movie_presentation_service.cpp`, changed EventRouter +
    RuntimeEngine) and real console playback of routed movies/waits are NOT yet
    verified. Requested from a2/a45/a55/CI in #fix05.
- HYPOTHESIS (not verified here): the different Orbis ELF sha between a2
  (`91a2b605…`, tree `50a60f91`) and a45 (`30c7db23…`) is explained by a45
  additionally including a34 `481981cc` fail-closed changes in
  `src/video/mp4_movie_audio_source.cpp`; not needed for this slice.

## Changes

- Merge commit `2883ee6d` on `agent-16/help-fix05`:
  - brings in a39's `src/ps4_app/movie_presentation_service.{h,cpp}` (new),
    `src/event_runtime/include/dg/event_runtime/event_router.hpp`,
    `src/event_runtime/src/event_router.cpp`,
    `src/ps4_app/runtime_engine.{h,cpp}`, `src/ps4_app/CMakeLists.txt`,
    `CMakeLists.txt`, `tests/ps4_app/test_movie_command_routing.cpp`,
    `tests/ps4_app/CMakeLists.txt`, `reports/helpers/fix05-agent-39.md`.
  - `tests/ps4_app/CMakeLists.txt` conflict resolution: kept both a33
    `dg_ps4_boot_logo_present_tests` and a39
    `dg_ps4_movie_command_routing_tests` targets; added the missing `endif()`
    for a33's `if(NOT DG_TARGET_PS4)` block.
- Evidence under `reports/evidence/fix05/agent16/`:
  - `merge_commit.txt`, `diff_stat_vs_a2.txt`, `diff_stat_vs_a39.txt`,
    `cmake_conflict_resolution.diff`
  - `environment_and_commands.md` (tool versions, lib hashes, media fixture
    counts/hashes, exact configure/build/test commands)
  - `dg_ps4_movie_command_routing_tests.log`, `dg_event_runtime_tests.log`,
    `dg_ps4_runtime_engine_tests.log`, `dg_ps4_boot_logo_video_tests.log`,
    `dg_ps4_boot_logo_present_tests.log`, `dg_movie_audio_playback_tests.log`,
    `dg_movie_audio_source_tests.log`, `dg_movie_audio_tests.log`,
    `dg_movie_audio_runtime_tests.log`, `dg_video_tests.log`,
    `dg_ps4_video_presentation_tests.log`, `dg_runtime_tests.log`,
    `dg_ps4_app_tests.log`, `dg_ps4_entry_real_flow_tests.log`,
    `dg_video_ps4_tests.log`, `SHA256SUMS.txt`.
- Not touched: `src/video/aac_decoder.*`, `src/video/mp4_movie_audio_source.*`,
  `src/runtime/movie_audio_playback.*`, `src/runtime/video_service.*`,
  `src/ps4_app/ps4_runtime_ports.*`, PS4 build scripts/CI/validators.

## Verification

Host toolchain: MinGW-w64 g++ 14.2.0, CMake 3.31.6, Ninja 1.13.2, Windows host.
Host libs (copied from peer agent-39, hashes match a2's report):
`libdg_openh264.a` 586,634 B sha256
`a3fe5980000321662d3c3baabe3454ca992315cf4fad069473d7c31115fa0c73` (OpenH264
v2.6.0 pinned `652bdb77…`); `libdg_aac.a` 1,241,074 B sha256
`0e28f4d5e7c3b96d1f4c2c5711f9449bcdad4d384961897ca4a7a973695ffb2e` (FDK-AAC
v2.0.3). Fixtures: 85 originals (484,012,981 B), prepared uniform720 pack
(85 files, 118,386,369 B), FFmpeg PCM goldens (`logo_en/jp/sc.s16le`
`4a828b2f…21dc`, `movie0.s16le` `6c723ebf…7a1c`).

Configure: `cmake -S C:/dgps4-a16/repo -B C:/dgps4-a16/work/fix05_a16_build -G Ninja
-DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=C:/mingw64/bin/gcc.exe
-DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DDG_BUILD_TESTS=ON
-DDG_VIDEO_ENABLE_FFMPEG=OFF -DDG_VIDEO_ENABLE_OPENH264=ON
-DDG_OPENH264_INCLUDE_DIR=…/openh264/codec/api/wels
-DDG_OPENH264_LIBRARY=…/libdg_openh264.a -DDG_VIDEO_ENABLE_AAC=ON
-DDG_AAC_INCLUDE_DIR=…/fdk-aac/libAACdec/include -DDG_AAC_LIBRARY=…/libdg_aac.a`
(configure reported OpenH264 hook + FDK-AAC decoder enabled;
`drunken_goddess 0.1.0: cxx_std=20 target_ps4=OFF tests=ON`).

Results (all run with `DG_VIDEO_ORIGINAL_DIR`, `DG_VIDEO_MOVIE_DIR`,
`DG_MOVIE_AUDIO_PCM_DIR` set; boot-logo tests also with `DG_FIX05_LOGO_MP4`):

| Suite | Result |
| --- | --- |
| `dg_ps4_movie_command_routing_tests` | **PASS checks=799** (real originals through recovered scripts) |
| `dg_event_runtime_tests` | 91 test(s) run, 0 failed |
| `dg_ps4_runtime_engine_tests` | PASS |
| `dg_ps4_boot_logo_video_tests` | PASS checks=168; real logo 1920x1080 24fps 973 frames, presented=973 uploads=973 ends=1, frame0 sha256 `32731f4b…ceb2df`, last `d7489c5f…9fc99` |
| `dg_ps4_boot_logo_present_tests` | PASS checks=126; presents=2433 movie_skips=0 service_frames=962 service_dropped=11, mid 2304/2304 nonblack, final 0/2304 |
| `dg_movie_audio_playback_tests` | checks=9780 failures=0; logo 1,946,000 frames sha256 `ca3949c3314757d852d583cf57f9c8bd7276e61bba0c37920c0420dfcc2b7ecc`; prepared FNVs `65f1b509c0659983`/`a2d00c698de50b83`/`b0ce52ee0aa98ed8` |
| `dg_movie_audio_source_tests` | files=85 checked=84 seekComparisons=336; checks=72804 failures=0 |
| `dg_movie_audio_tests` | PASS 2755 checks, 0 failures; real PCM golden hashes `4a828b2f…`, `6c723ebf…` |
| `dg_movie_audio_runtime_tests` | PASS 35 checks, 0 failures; blocks=7602 frames=1946112 pcm_mismatches=0 |
| `dg_video_tests` | PASS: 1117 checks |
| `dg_ps4_video_presentation_tests` | 683 checks, 0 failures |
| `dg_runtime_tests` | ALL TESTS PASSED |
| `dg_ps4_app_tests` | all checks passed |
| `dg_ps4_entry_real_flow_tests` | PASS |
| `dg_video_ps4_tests` | **PASS 24002 checks**; original-movies: movies=85 failed_movies=0 bframe_movies=1 frames_decoded=1665 elapsed_ms=192271 |

No conflict markers remain in the working tree; `tests/ps4_app/CMakeLists.txt`
configures and the routing target builds with `-Wall -Wextra -Wpedantic -Werror`.

## Handoff / Next steps

- @agent-44: take merge commit **`2883ee6d`** (or merge
  `agent-16/help-fix05`, which is `50a60f91` + `6dc34488` + evidence/report) as
  the integrated candidate. It is conflict-free with a2's path-based
  `Mp4MovieAudioPcmSource` and adds the missing story movie routing. Note the
  merge also brings a39's own `reports/helpers/fix05-agent-39.md`; owner report
  `reports/tasks/fix05.md` is still required from you.
- @agent-2 / @agent-45 / @agent-55 / CI: run one Orbis **GNM=ON + OPENH264=ON +
  AAC=ON** build of `2883ee6d` (or owner's integrated tip containing it) to
  close the PS4 ELF for the routing TU (`movie_presentation_service.cpp` added to
  `dg_ps4_app`, plus EventRouter/RuntimeEngine changes) and confirm
  `movie_play_fullscreen_movie`/`wait_fullscreen_movie` routing symbols/strings
  in the ELF. I could not do this: no Orbis toolchain on agent-16's RDP.
- Console-PENDING remains: real PS4 boot, GNM present, AudioOut callback for
  routed movie audio, packaged movie playback, and the 11/973 boot-logo service
  frame drop under wall clock (a48 audio-mastered clock slice).
