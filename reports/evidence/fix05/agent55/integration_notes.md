# fix05 agent-55 integration notes (owner 58eb89f8 + a33 d78ed761 + a43 a676018f)

## Merge base
- Worktree started at owner `agent-44/fix05` @ `58eb89f8` (`aac_decoder` D1-D4/M1-equivalent
  wrapper fixes + `Mp4MovieAudioPcmSource` borrowing an opened `Mp4Demuxer&` + 85-original tests).
- Cherry-picked a33 `d78ed761` cleanly -> `d364a7cd` (boot logo presentation:
  `shared_video_tick` -> `Ps4RuntimePorts::tickBootVideo`, `VideoServiceBootLogoBackend`
  tick hook, `test_boot_logo_presentation_review.cpp` 126 checks).
- Cherry-picked a43 `a676018f` (`--no-commit`). Conflicts resolved:

## Conflicts resolved
1. Root `CMakeLists.txt` `_dg_required_targets`: owner had `dg_movie_audio_source_tests`
   twice; a43 added `dg_movie_audio_playback_tests`. Kept one `dg_movie_audio_source_tests`
   + `dg_movie_audio_playback_tests`.
2. `tests/video/CMakeLists.txt`: both branches defined `dg_movie_audio_source_tests` with
   different sources (`movie_audio_source_tests.cpp` owner vs `mp4_movie_audio_source_tests.cpp`
   a43). Kept owner's target; removed a43's duplicate file from the build.
3. `src/video/mp4_movie_audio_source.{h,cpp}` add/add: kept owner 58eb89f8 adapter
   (caller-owned `Mp4Demuxer&`, `outputDelay`/`editMediaTime` head trim, 8-AU seek pre-roll,
   tail zero-pad) and discarded a43's path-based duplicate.

## Adaptations to owner adapter API
- `src/runtime/movie_audio_playback.{h,cpp}`:
  - Added owned `dg::video::Mp4Demuxer demux_;` declared before `source_` (source borrows it;
    destroyed after source) and opens/closes it in `prepare()` / `stop()` / failure paths.
  - `source_.open(demux_, &err)` + `totalPresentationFrames()` instead of `info().presentedFrames`.
- `src/video/mp4_movie_audio_source.{h,cpp}` minimal reviewer additions:
  - Diagnostic accessors used by the playback tests and `VideoService` report:
    `editMediaTime()`, `framesDelivered()`, `timelinePositionFrames()`, `tailZeroFrames()`,
    `accessUnitsDecoded()`, `decodeErrors()`, `seeks()` (wrapping existing `stats_`).
  - Counters maintained in `open()/seekTo()/decodeNextAccessUnit()/readPcm()`;
    `timelinePositionFrames_` resets per seek epoch, `framesDelivered_`/`tailZeroFrames_`
    are cumulative since `open()`.
  - Fail-closed error consistency: failed `open()` and invalid/unopened `seekTo()` now set
    `error_` so `lastError()` matches the returned error (previously only decode/seek-reopen
    failures populated `lastError()`).
- `tests/runtime/movie_audio_playback_tests.cpp`: adapted to owner accessors
  (`editMediaTime()`, `headTrimFrames()`, `totalPresentationFrames()`, `stats()` etc.);
  `loadReferencePcm` opens an `Mp4Demuxer` before `Mp4MovieAudioPcmSource::open`.
- `src/ps4_app/ps4_runtime_ports.cpp`, `video_service.{h,cpp}`, `tests/runtime/CMakeLists.txt`,
  `src/runtime/CMakeLists.txt`, `src/video/CMakeLists.txt` auto-merged from a43.

## Preserved extra verification
- Restored a43's exhaustive source suite as a separate target
  `dg_mp4_movie_audio_source_tests` (`tests/video/mp4_movie_audio_source_tests.cpp`), adapted
  to `open(demux)` via `openSource()` helper, with `source.info()` checks mapped to owner
  accessors. It adds 16,308 checks: independent reference decode vs owner adapter over all 85
  originals (84 AAC, 1 no-audio fail-closed), 333 bit-exact seek-slice comparisons
  (movie0 every ~1/48 s + sub-frame offsets; logos incl. duration-0.01/-0.002; other movies),
  plus prepared-pack edit-list/tail-zero/seek checks.
