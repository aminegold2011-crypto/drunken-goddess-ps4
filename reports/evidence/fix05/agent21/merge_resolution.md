# fix05 agent-21 — merge resolution and cross-review notes

Scratch integration tree: C:\dgps4-a21\work\integ (branch agent-21/fix05-integ, local only, not pushed)

## Commits
- a6703a26 = 58eb89f8 (owner) + d78ed761 (agent-33 boot logo through shared VideoService).
  Eight add/add conflicts (agent-33 re-landed agent-13's P01-D shared-VideoService files);
  `git diff 58eb89f8 d4df7275` (a13) was empty, so agent-33 = a13 + boot-logo edits;
  resolved with --theirs (a33) and verified the shared-VideoService + boot-logo files are a33's.
- 3da2e1d4 = merge of a6703a26 + a676018f (agent-43 production movie audio path).

## Conflicts in step 2 and how resolved
1. `src/video/mp4_movie_audio_source.h/.cpp` (both rewrote the file):
   - owner 58eb89f8: external-demuxer adapter design (`Mp4MovieAudioPcmSource` adapter around a caller-supplied demuxer) + owner tests `tests/video/movie_audio_source_tests.cpp`.
   - agent-43 a676018f: path-owning production source (`Mp4MovieAudioPcmSource::open(mp4Path)` using in-tree Mp4Demuxer + AacDecoder), `MovieAudioPlayback`, `VideoService::movieAudio()`, `mixMovieAudio()`, PS4 `openWithCallback` audio render, tests `tests/video/mp4_movie_audio_source_tests.cpp` + `tests/runtime/movie_audio_playback_tests.cpp`.
   - Resolved: keep a43's mp4_movie_audio_source.{h,cpp} (the API is incompatible with owner's adapter; a43's is the one wired into VideoService/ps4_runtime_ports). Owner's `tests/video/movie_audio_source_tests.cpp` is left in the tree but NOT compiled (CMake taken from a43). This divergence must be resolved by the owner/integrator.
2. `src/video/aac_decoder.{h,cpp}`: owner's version kept (already contains a42's D1-D4/M1 fixes: symbolic FDK error names, ASC parse in open/info, pre-Fill buffer-size reject, split-AU pending+history replay, validated no-op flush). It differs from a43's copy only by a43 not carrying those later fixes; `tests/video/aac_decode_tests.cpp` passes both contracts (see host test log). Note owner's header lacks a42's public `aacFdkErrorName` helper.
3. `CMakeLists.txt` (top-level): a43's `tests/runtime` / `tests/video` wiring kept. `tests/video/CMakeLists.txt`: a43's target `dg_movie_audio_source_tests` (source `mp4_movie_audio_source_tests.cpp`) kept, owner's `movie_audio_source_tests.cpp` target dropped.
4. `src/runtime/video_service.{h,cpp}`, `src/runtime/CMakeLists.txt`: a43's additions merged cleanly (auto-merge or manual; no behavior change to owner code).
5. `src/ps4_app/ps4_runtime_ports.cpp/h`, `ps4_entry.cpp`, `runtime_engine.{h,cpp}`, `boot_logo_video_backend.{h,cpp}`: combined a33's shared VideoService/boot-logo API (`videoService()/preloadMovie()/playMovie()/playBootLogo()/stopMovie()/moviePlaying()/tickBootVideo()`) with a43's `AudioCallbackState`, `audioRenderCallback()`, `openWithCallback` audio open, `video_config.movieAudioEnabled`, `movieAudio()` store/clear, and `runtime_engine` shared-service injection.

Final integrated tree diff vs owner 58eb89f8: 38 files changed, 6059 insertions(+), 305 deletions(-).

## Cross-review findings (verified in source and Orbis ELF)
- `mixMovieAudio()` (src/runtime/movie_audio_playback.cpp:127-154) is real: skips when null/unprepared, renders 256-frame grain chunks through `MovieAudioPlayback::renderFloat`, sums into the mixer output, clamps [-1,1]. `renderFloat` emits silence without consuming PCM when not attached or when the clock is unavailable.
- `ps4_runtime_ports.cpp` production callback (lines 134-162) renders the d06 mixer then mixes the movie soundtrack on the Ps4AudioRuntime audio thread; audio open uses `openWithCallback` with callback state (no allocation/logging in callback).
- VideoService hooks call `movieAudio_.prepare/start/seek/stop/clearRepayment` at preload/play/seek/stop/resume (a43 lines listed in video_service.cpp: 501, 571, 714, 729, 936).
- `video_config.movieAudioEnabled` defaults false; on PS4 set to `impl_->config.enable_audio` inside the `uses_presenter && presenter` branch (GNM=ON path).
- GNM=OFF builds constant-fold the whole post-GNM-check body of prepareTitle away (see orbis_builds.txt), so only the GNM=ON Orbis ELF exercises the real a43/a33 wiring at compile/link level.
- No placeholders found in the merged movie audio path (FDK AAC decoder + demuxer + feeder + callback all real; FFmpeg hook remains deliberately stub-false with OpenH264 compiled true).
- Hardware PS4 execution of audio/video is NOT verified (no console attached to agent-21): console-PENDING.
