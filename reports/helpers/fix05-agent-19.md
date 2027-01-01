# fix05 — helper agent-19: boot Notice-phase Fam clip + confirmed Start_INST timeline parity

## Summary

Replaced the synthetic 0.75 s (45-tick) `NoticeState` hold gate with the original
`WB_Boot` notice-phase behaviour confirmed from the shipped game data:
`WB_Boot.RequestStart` opens/plays the Fam standby clip
`T_FAM_STANDBY_A_TYPEC_07` (`Movie/Fam/T_FAM_STANDBY_A_TYPEC_07.mp4`, 2560x1440
H.264 Main@L5.0 24 fps 24 frames, 1.0 s, AAC-LC 48 kHz stereo) and the notice
auto-advances after the confirmed `Start_INST` 5.5 s timeline (fade_in 0.5 +
hold 4.5 + fade_out 0.5 = 330 ticks at 60 Hz), closing the clip before the
localized logo movie starts. Notice clip play failure is non-fatal; a skip input
after `min_input_seconds` stops the active clip before entering the logo state.

The change covers the gameplay boot state machine, the headless boot slice
(metadata verification + golden), the p75 boot harness (notice media trace +
goldens), the ps4 runtime boot logo backend/docs and parity trace, playthrough
tick composition, and the host/real-decode tests. Real decode evidence now
includes the original Fam clip decoded through the shared `VideoService`
(OpenH264 v2.6.0 software decode hook): 2560x1440, 24 frames, 1.0 s, first
RGBA frame sha256 `026b8d33...`, and the total boot ticks moved from 2482 to
2767 (+285 = 330 - 45 notice gate ticks).

Base: `origin/agent-44/fix05` (`5659cee6`), branch `agent-19/help-fix05`.
Host-only evidence; PS4 console hardware verification of the notice clip is
PENDING (see Handoff / Next steps).

## Findings

- `C:\dgps4-cache\analysis\video\Fam\T_FAM_STANDBY_A_TYPEC_07.mp4` exists
  (extracted from the original pak): 445,146 bytes, sha256
  `b57ec5a2016607b621cbc5a67393239d507b7798499c686ae933e189ccb62550`, matching
  `analysis/video/video_inventory.json` (`data_size=445146`, video `h264`
  2560x1440, audio `aac`, container duration 1.0 s).
- `data/config/boot_config.json` already carries the confirmed evidence:
  `notice_timeline.fam_clip = "T_FAM_STANDBY_A_TYPEC_07"`,
  `fam_clip_seconds = 1.0`, `fade_in_seconds = 0.5`, `hold_seconds = 4.5`,
  `fade_out_seconds = 0.5`, `total_seconds = 5.5`, ticks 30000/300000/330001 at
  60000 ticks/s, source `WB_Boot Start_INST export 41`, plus
  `logo_media.fam_clip` metadata (name, relative_path, bytes, sha256, duration,
  video, audio).
- Pre-fix port behaviour: `NoticeState::on_enter` recorded only text/auto_advance
  and never played a clip; `NoticeState::update` gated auto-advance on
  `timing.hold_seconds = 0.75` (45 ticks); `ConvertedBootMediaPlayer` verified
  only 3 logo records; boot harness `auto_gate_ticks_ = 45`; runtime progress
  bar used `timing.hold_seconds`.

## Changes

### Boot state machine (`src/gameplay/boot_sequence.h/.cpp`)
- Added `BootConfig.notice_movie`
  (`Movie/Fam/T_FAM_STANDBY_A_TYPEC_07.mp4`); `validate_boot_config` rejects
  an empty `notice_movie` (`notice/logo movie ids ... must be non-empty`).
- `NoticeState::on_enter` calls `media->play(notice_movie,
  confirmed_notice_timeline.fam_clip_seconds)` and records `play_notice_media`
  with `uri=...`; failure records `notice_media_failed` and is non-fatal.
- `NoticeState::update` steps the notice clip while active, records
  `notice_media_finished` / `notice_media_failed`, and auto-advances when
  `phase_elapsed >= confirmed_notice_timeline.total_seconds` (5.5 s) instead of
  `timing.hold_seconds`; timeout mode still uses `timing.timeout_seconds`.
- Skip (`Confirm`/`Cancel` after `min_input_seconds`) stops the active notice
  clip before `make_logo_state`.

### Boot slice (`src/bootslice/boot_slice.h/.cpp`, `boot_slice_main.cpp`)
- `load_boot_config_from_repo` validates `notice_timeline.fam_clip` equals
  `T_FAM_STANDBY_A_TYPEC_07`, validates `logo_media.fam_clip`
  (name/relative_path/bytes/sha256/duration/video/audio) and sets
  `cfg.notice_movie = "Movie/Fam/" + fam_clip + ".mp4"`.
- `ConvertedBootMediaPlayer::Impl::load_metadata` verifies 4 inventory records
  (EN/JP/SC logos + FAM notice clip) against `video_inventory.json` and
  `boot_config.json` (`logo_media.fam_clip`, `notice_timeline`); FAM record
  yields metadata_verified=true, payload_present=false with 2560x1440 h264/aac
  and 445146 B sha256 `b57ec5a2...`.
- Added `play_calls_for(uri)` per-URI play counters (including failed attempts);
  `play()` resets `duration` on failure, uses `boot media ...` error text, and
  supports the FAM variant via the injected backend.
- `BootSliceResult` adds `notice_movie_uri`, `notice_media_played`,
  `notice_media_finished`, `notice_media_duration_seconds`; summary JSON and
  golden entries add `notice.movie_uri`, `notice.media_played`,
  `notice.media_finished`, `notice.media_duration_seconds`, and the 4th media
  record (`media.FAM.*`, `media.count=4`). Logo fields are attributed via
  `play_calls_for(ctx.logo_uri)`.
- CLI usage text updated (`--media-failure` -> "boot media playback failure").

### Boot harness (`src/boot_harness/boot_harness.h/.cpp`, `data/config/boot_harness_scenarios.json`)
- `auto_gate_ticks_` derives from `confirmed_notice_timeline.total_seconds`
  (330 ticks); `enter_notice` plays `config_.notice_movie` and emits
  `notice_entered` media fields + video `play` record; `update_notice` emits
  video `end`/`skip`, `notice_media_finished` / `notice_media_failed`, and stops
  the clip on skip/auto-advance.
- `BootHarnessResult` adds `notice_media_asset`, `notice_media_uri`,
  `notice_media_duration_ticks` (60), `notice_media_play_tick`,
  `notice_media_finish_tick`, `notice_media_finish_reason`,
  `notice_auto_gate_ticks` (330); summary JSON and harness golden include them.
- Scenario description/note for `replay_boot_flow` updated to the confirmed Fam
  clip / 330-tick gate.

### Runtime, parity trace, playthrough
- `src/ps4_app/boot_logo_video_backend.h/.cpp`: documented/parameterized as
  boot media backend (FAM notice clip + localized logo; catalog key strips
  directory prefix, loopCount 0).
- `src/runtime/parity_trace.h/.cpp`: emits video_cue `play`/`complete`/`stop`
  for the notice clip (`play_notice_media`, `notice_media_finished`,
  `notice_media_failed`, `skip` in `boot_notice`).
- `src/runtime/runtime_app.cpp`: notice progress bar uses confirmed timeline
  total seconds (or timeout when auto-advance is off).
- `src/playthrough/playthrough.cpp`: playthrough tick bases shifted +285
  (2549 -> 2834 final title tick) to account for the 5.5 s notice gate.

### Tests and goldens
- `tests/test_boot_sequence.cpp`: `fast_config()` shortens the confirmed
  timeline consistently; default-config test asserts `notice_movie` and rejects
  empty; existing play-count expectations updated (notice + logo = 2); added
  `notice_auto_advance_uses_confirmed_start_inst_timeline`,
  `notice_media_play_failure_is_non_fatal`,
  `notice_skip_stops_active_clip_before_logo` (50/50 tests).
- `tests/bootslice/test_boot_slice.cpp`: 4 media records, FAM metadata fields,
  FAM headless playback + per-URI play counts, notice slice fields
  (`notice_media_played/finished/duration`), non-fatal notice failure before
  fatal logo failure.
- `tests/boot_harness/test_boot_harness.cpp`: notice media fields, 330-tick
  gate, updated tick counts (replay 2841 ticks).
- `tests/ps4_app/test_boot_logo_video.cpp`: 4 media records incl. FAM; real
  original decode test copies/uses the Fam clip (preload key
  `T_FAM_STANDBY_A_TYPEC_07.mp4`), asserts notice backend/video 2560x1440 /
  24 frames / 1.0 s / non-empty frame0 sha, logo still 1920x1080 973 frames,
  shared VideoService stats preloads=2, plays=2, ends=2, presented>=997,
  boot_ticks>2400; prints notice_* fields in the `real-logo:` log line.
- `tests/ps4_app/test_boot_logo_av_integration.cpp`: preload_calls=2 (notice
  clip preload fails non-fatally when movie_60.mp4 is not copied), preloads=2,
  preloadFailures=1, logo still plays/ends once.
- `tests/loc_ui/test_loc_ui.cpp`, `tests/persistence/test_persistence.cpp`,
  `tests/playthrough/test_playthrough.cpp`: fast timeline overrides / adjusted
  tick expectations.
- Regenerated committed goldens:
  `tests/bootslice/golden/boot_slice_golden.txt`,
  `tests/boot_harness/golden/{first_run,replay_boot_flow,returning_player}.txt`.

## Verification

Environment: Windows host, MinGW g++ 14.2.0 (`C:/mingw64/bin/g++.exe`), CMake +
Ninja, OpenH264 v2.6.0 + FDK-AAC v2.0.3 host static libs
(`libdg_openh264.a` sha256 `00fd1859...`, `libdg_aac.a` sha256 `0e28f4d5...`),
`DG_VIDEO_ENABLE_FFMPEG=OFF`, `DG_VIDEO_ENABLE_OPENH264=ON`,
`DG_VIDEO_ENABLE_AAC=ON`.

Configure/build:
```
cmake -S C:/dgps4-a19/repo -B C:/dgps4-a19/work/fix05-a19/build-host -G Ninja ^
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe ^
  -DDG_BUILD_TESTS=ON -DDG_VIDEO_ENABLE_FFMPEG=OFF -DDG_VIDEO_ENABLE_OPENH264=ON ^
  -DDG_OPENH264_INCLUDE_DIR=.../openh264-src/codec/api/wels ^
  -DDG_OPENH264_LIBRARY=.../openh264-host/libdg_openh264.a ^
  -DDG_VIDEO_ENABLE_AAC=ON -DDG_AAC_INCLUDE_DIR=.../fdk-aac-src ^
  -DDG_AAC_LIBRARY=.../aac-host/libdg_aac.a
cmake --build . --target dg_boot_sequence_tests dg_boot_slice_tests dg_boot_harness_tests ...
```
Result: all affected targets compiled cleanly (no warnings shown in tail).

Golden regeneration:
```
dg_boot_slice_cli.exe --repo-root . --output-dir <tmp> --fresh --emit-golden <tmp>/golden_new.txt
dg_boot_harness_cli.exe --repo-root . --output-dir <tmp>/<s> --scenario <s> --fresh
```
Boot-slice golden diff vs base: `ticks 2482 -> 2767`,
`simulated_seconds 41.366667 -> 46.116667`,
`notice.movie_uri=Movie/Fam/T_FAM_STANDBY_A_TYPEC_07.mp4`,
`notice.media_played=true`, `notice.media_finished=true`,
`notice.media_duration_seconds=1.000000`, `media.count 3 -> 4`,
`media.FAM.{name,variant,relative_path,uri,data_size=445146,sha256=b57ec5a2...,
duration_seconds=1.000000,width=2560,height=1440,video_codec=h264,
audio_codec=aac,metadata_verified=true,payload_present=false}`, trace hash
`f476557f2ade1144 -> 812809e0e1335e2a` (lines 35->37, entries 26->28).

Test results (all observed in this workspace after the final edits):
- `dg_boot_sequence_tests.exe`: `Summary: 50/50 tests passed, 0 failed checks`
  (3 new notice tests OK).
- `dg_boot_slice_tests.exe`: `[==========] 12 test(s) run, 0 failed`.
- `dg_boot_harness_tests.exe`: `[==========] 7 test(s) run, 0 failed`.
- `dg_ps4_boot_logo_video_tests.exe`: `PASS checks=180`, EXIT=0. Real decode
  log:
  `real-logo: backend=ps4-openh264-software-decode video=1920x1080 fps=24 frames=973 duration=40.5417 notice_played=1 notice_backend=ps4-openh264-software-decode notice_video=2560x1440 notice_frames=24 notice_duration=1 notice_frame0_rgba_sha256=026b8d3396c517a3789c43409df5bc48ef0b2ece17e466dbd8134feb1c129e1c boot_ticks=2767 presented=997 uploads=997 ends=2 elapsed_ms=48494 frame0_rgba_sha256=32731f4b47885d3b4f95968d17193edda666ec8567b95fa53b07fed603ceb2df last_rgba_sha256=d7489c5f92e95426f405806b89a221d798c8dd31992b20de26caf7a97789fc99`
- `dg_boot_logo_av_integration_tests.exe`: `PASS checks=772`, EXIT=0.
- `dg_ps4_boot_logo_present_tests.exe`: `PASS checks=66`, EXIT=0.
- `dg_playthrough_tests.exe`: `[==========] 2 test(s) run, 0 failed`.
- `dg_persistence_tests.exe`: `Summary: 25/25 tests passed, 0 failed checks`.
- `test_loc_ui.exe`: `TOTAL: 8456 checks, 0 failure(s)`.
- `dg_runtime_tests.exe`: `ALL TESTS PASSED`.
- `dg_ps4_runtime_engine_tests.exe`: `PASS`.
- `dg_runtime_app_tests.exe`: `Summary: 26/26 tests passed, 0 failed checks`.
- `dg_ps4_app_tests.exe`: `all checks passed`; `dg_ps4_runtime_real_flow_tests.exe`:
  `all checks passed`; `dg_ps4_runtime_entry_flow_tests.exe`: `PASS`;
  `dg_ps4_entry_real_flow_tests.exe`: `PASS`; `dg_fix05_av_parity_tests.exe`:
  EXIT=0.

Note on reconstruction: the previous session's uncommitted tree was lost when
the RDP was replaced; 76 of 81 tool edits were replayed from the session archive
and the 5 archive-truncated edits (NoticeState, boot-slice metadata loader,
player play(), 3 notice tests, test_boot_logo_video checkout block) were
reconstructed against the surrounding replayed code and the documented expected
outputs. The final build reproduces the earlier verified metrics exactly
(180 checks, notice frame0 sha `026b8d33...`, boot_ticks=2767, presented=997).

## Handoff / Next steps

- Committed on `agent-19/help-fix05` (base `origin/agent-44/fix05`
  `5659cee6`); helper report this file. No originals or raw media committed; only
  source, tests, config and small golden text files.
- Owner/integrator: merge/cherry-pick `agent-19/help-fix05` into the fix05/
  main line. It touches boot gameplay, boot slice, boot harness + goldens,
  ps4_app backend docs, runtime parity trace, runtime_app progress and
  playthrough tick bases.
- Console-PENDING: this verification used the host OpenH264 software decode
  hook through `RuntimeEngine` + `VideoService`. Real PS4 hardware playback of
  the 2560x1440 Fam notice clip through the Orbis decoder (and its downscale/
  re-encode policy per `video_inventory.json` `ps4_playback.recommended_target`
  1920x1080 H.264) still needs a console run; the shared VideoService/preload/
  play/end lifecycle is asserted on host (preloads=2, plays=2, ends=2,
  presented>=997) and the prepared-movie catalog path is unchanged.
- If any CI golden test compares the old 0.75 s notice timing or 2482/2549 tick
  bases, update it from `tests/bootslice/golden/boot_slice_golden.txt` and
  `tests/boot_harness/golden/*.txt` regenerated here (replay final tick 2834,
  2841 harness ticks; playthrough bases 2835+).
