# fix05 helper round 2 — agent-59: WaitFullscreenMovie MaxWaitSeconds timer + original movie-command routing audit

## Summary

Round 2 of helper agent-59 on `fix05` (owner agent-44). Non-overlapping slice:
original-data audit of every recovered EventScript movie command against the
prepared movie manifest, plus a concrete fix to agent-39's
`MoviePresentationService` (commit `6dc34488`) on the integrated candidate
`agent-2` `50a60f91`.

Confirmed defect fixed: `MoviePresentationService` ignored the recovered
`BCS_ChobiCommand_WaitFullscreenMovie.MaxWaitSeconds` field. The original
handler (`0x144d8e6a0`, constructor `0x144d8e590`, callback `sub_144d8e800`)
arms a MaxWaitSeconds timer with recovered CField default
`float32 0x41700000 = 15.0` (`MaxWaitSeconds @0x98`) and resolves the wait
when either the movie end delegate or this cap fires; a39's port resolved the
wait only when the fullscreen movie ended and never read the cap. A second,
related defect was found while wiring it: `ScriptVm::handle_external`
(`src/story/src/vm.cpp`) emits `wait_fullscreen_movie` with the raw
`properties` object only (no normalized top-level `max_wait_seconds`), so the
port must read `properties.MaxWaitSeconds` as well as the normalized key.

## Findings

1. Recovered contract (committed evidence, no cache needed):
   - `src/story/src/recovered_bcs_handlers.cpp`:
     `CFIELD|MaxWaitSeconds|0x98|float32 0x41700000|15.0` and handler row
     `WaitFullscreenMovie|... 0x144d8e6a0 ... Requires world and world+0x9e8
     movie object, rejects zero movie id, stores weak references, binds
     callback sub_144d8e800, arms MaxWaitSeconds timer (default 15.0f) and
     returns true.`
   - `arm_wait`: `if (max_wait_seconds > 0.0f && world_valid) ... timer_seconds
     = max_wait_seconds` (same guard as `bcs_arm_wait_timer`).
   - `src/story/src/command_table.cpp`: `WaitFullscreenMovie|MaxWaitSeconds|
     FloatProperty|0x98|0x98` and normalized field name `max_wait_seconds`.
   - `src/story/src/vm.cpp`: `handle_external()` builds
     `make_base_payload(export)` = `{class_name, properties}` only, so the
     serialized `MaxWaitSeconds` lives at `payload.properties.MaxWaitSeconds`
     (or the 15.0 default when not serialized; the 15 story-bundle
     WaitFullscreenMovie exports carry no explicit property).
2. a39 `MoviePresentationService::tick(double /*delta_seconds*/)` discarded
   the frame delta entirely; `wait_pending_` resolved only after the movie
   ended (`active_fullscreen_ == false`). No timeout counter or cap existed,
   and `wait_fullscreen_movie` never read `MaxWaitSeconds`.
3. Original-data movie-command audit (script `work/a59_r2/audit.py`, output
   `work/a59_r2/audit_out.json`, sources `analysis/gameplay/story_bundle.json`
   3,475,630 B, `analysis/video/prepared_movies_manifest.json` 165,744 B,
   `analysis/gameplay/extracted/ui/comic_movies.json` 8,597 B sha256
   `0f487b3c9ab79b87b5c2295e1cabb87e3c93c34e041f59b46a049b7b09242ed6`):
   - 37 movie-class exports in the 126 recovered scripts: 13 PlayMovie, 9
     PlayFullscreenMovie (dispatch `generic`), 4 WaitFullscreenMovie, 3
     WaitMovieTime, 3 HideFullscreenMovie, 2 PlaySkillMovie, 2 PreloadMovie,
     1 StopMovie, 1 PauseMovie (counts include non-movie command rows such as
     `BCS_ChobiCommand_Wait...`; 26 carry a `Movie` property reference).
   - All 26 movie references resolve: 0 unresolved. 11 comic data assets
     map through the a39 embedded alias table, which matches
     `comic_movies.json` exactly (11/11, 0 mismatches; the a39 test already
     re-checks the JSON hash). The 26 refs resolve to 21 distinct prepared
     movie_XX.mp4 files.
   - Every referenced movie except `T_FAM_RULE_CUTIN` (movie_51, 42 frames,
     no audio) has audio in the prepared manifest; 0 missing.
4. Integration note: merging `6dc34488` onto `50a60f91` conflicts in
   `tests/ps4_app/CMakeLists.txt` (a33 boot-logo present test block added
   next to a39 movie routing test block; both add `add_test(...)` +
   `endif()`). Resolution keeps both targets; the merged tree configures
   cleanly (CMake 3.31.6 + Ninja).

## Changes

Branch base: `50a60f91` + merge `6dc34488`, delivered as helper branch
`agent-59/help-fix05` (fast-forward on top of round 1 `068dc491` via merge).

- `src/ps4_app/movie_presentation_service.h`
  - `kDefaultWaitMaxSeconds = 15.0` (recovered CField default 0x41700000).
  - `waits_resolved_by_timeout` stat, `waitElapsedSeconds()`,
    `waitMaxSeconds()`, private `wait_elapsed_seconds_`/`wait_max_seconds_`.
- `src/ps4_app/movie_presentation_service.cpp`
  - Parse `max_wait_seconds` / `MaxWaitSeconds` top-level and
    `properties.MaxWaitSeconds` (VM `handle_external` shape), fallback 15.0;
    non-positive disables the timer per `max_wait_seconds > 0` guard.
  - `tick(delta_seconds)` advances the wait timer and resolves a pending
    `wait_fullscreen_movie` when the cap elapses while the fullscreen movie
    is still active (counted in `waits_resolved_by_timeout`, invokes
    `resume_external_`); the movie itself is not stopped by the timer and
    keeps its own end/hide handling. Wait resolution by movie end is
    unchanged.
- `tests/ps4_app/test_movie_command_routing.cpp`
  - Added 4b coverage (40 new checks, total 245): explicit
    `max_wait_seconds=1.0` resolves at 10 ticks of 0.1 s while the 10 s movie
    keeps playing; VM-shaped `properties.MaxWaitSeconds=0.5` resolves at 5
    ticks; default (no property) uses 15.0 s so a 2 s movie resolves after
    playback, not by timeout; `max_wait_seconds=0` disables the timer and the
    wait resolves only at movie end.
- `tests/ps4_app/CMakeLists.txt`: conflict-resolved a33 + a39 test blocks for
  the integration merge (no test removed).
- `reports/helpers/fix05-agent-59-round2.md`: this report.

Round 1 branch content (`068dc491`: a33 boot-logo ordering + a43
MovieAudioPlayback adapted to `Mp4MovieAudioPcmSource`) is preserved in the
first-parent history of `agent-59/help-fix05`.

## Verification

Host (this RDP, no PS4 hardware, no Orbis toolchain, no OpenH264/FDK-AAC
libs present; OpenH264/AAC/FFmpeg hooks intentionally OFF for the host build):

```
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_C_COMPILER=C:/mingw64/bin/gcc.exe \
  -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe \
  -DDG_VIDEO_ENABLE_OPENH264=OFF -DDG_VIDEO_ENABLE_AAC=OFF \
  -DDG_VIDEO_ENABLE_FFMPEG=OFF -DDG_BUILD_TESTS=ON
ninja -j 12 dg_ps4_movie_command_routing_tests
./bin/dg_ps4_movie_command_routing_tests.exe
```

Observed output:

```
[test] EventRouter movie/wait capability filter keeps other events truthfully unrouted
[test] comic movie data-asset aliases match recovered comic_movies.json
comic-alias: checked=11 json_sha256=0f487b3c9ab79b87b5c2295e1cabb87e3c93c34e041f59b46a049b7b09242ed6
[test] MoviePresentationService state machine over synthetic 10-frame movie
synthetic: fullscreen_wait steps=10 presented=10 uploads=10 stops=1
wait-max-default: recovered=15
[test] real original movie decode through recovered scripts (OpenH264 + VideoService + RuntimeEngine)
real-movies: skipped (OpenH264 hook not compiled in this build)
dg_ps4_movie_command_routing_tests: PASS checks=245
```

The real-original movie decode leg of the test is skipped in this host build
(OpenH264 not compiled); a2/a39 host evidence for that leg on 50a60f91 and the
Orbis closure ELF `91a2b605` are unchanged by this slice. Original-data audit
was recomputed from committed JSON evidence (`work/a59_r2/audit.py`).

Truthful limits / blockers:
- No PS4 console run (PENDING; no hardware here). This change is host-verified
  only; console/Orbis rebuild is owned by a44/a55/a41.
- Original `sub_144d8e800` timer-callback semantics are taken from the p09
  contract + a39 disassembly summary: the timer resolves the wait; whether
  the original callback stops the fullscreen movie is not evidenced in the
  committed disassembly. The port keeps the movie playing and leaves its
  end/hide handling intact; treat that detail as a documented hypothesis, not
  a recovered fact.
- Original runtime cache `C:\dgps4-cache\original` was absent on this fresh
  RDP; audit used committed manifests/evidence only.

## Handoff / Next steps

- Owner a44: cherry-pick/merge `agent-59/help-fix05` (or take the diff to
  `movie_presentation_service.{h,cpp}` + test) into `agent-44/fix05` before
  the Orbis rebuild; also apply the `tests/ps4_app/CMakeLists.txt` merge
  resolution when combining `50a60f91` with `6dc34488`.
- Next agents: verify `sub_144d8e800` / timer delegate disassembly against
  the original exe for whether the MaxWaitSeconds expiry also stops the
  movie; a48 clock owner should confirm wait timeout ticks in wall-clock vs
  story-driven time; Fam movie routing (`PlayFamAnim`, 54/85 movies) remains
  unwired in ps4_app (a58 finding).
