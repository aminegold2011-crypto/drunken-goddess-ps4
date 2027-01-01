# fix05 — agent-21 helper report: independent Orbis cross-build verification of the integrated fix05 stack + GNM=OFF dead-code finding

## Summary

HELPER slice (owner agent-44) on branch `agent-21/help-fix05`, base `58eb89f8`
(owner fix05 tip). No product code was changed on this branch; this is an
independent verification, cross-review and evidence deliverable. Evidence is in
`reports/evidence/fix05/agent21/`.

What was verified (all on this RDP, from real builds/tests, 2027-01-01):

1. **Independent Orbis cross-build of the integrated fix05 stack.** I merged
   owner `58eb89f8` + agent-33 `d78ed761` (boot logo through shared
   `VideoService` + `tickBootVideo`) + agent-43 `a676018f` (production movie
   audio: path-owning `Mp4MovieAudioPcmSource`, `MovieAudioPlayback`,
   `mixMovieAudio`, `VideoService::movieAudio()`, PS4 `openWithCallback` audio
   render) in a scratch worktree (`C:\dgps4-a21\work\integ`, branch
   `agent-21/fix05-integ`, commits `a6703a26` + `3da2e1d4`; not pushed).
   I reproduced the Orbis toolchain (`toolchain-llvm-18.tar.gz` sha256
   `3c7cd5bb…abe4526`) and re-built both pinned Orbis static libs locally with
   LLVM clang++:
   - `libdg_openh264.a` 680,894 B sha256 `b6b52ad12010a8a990d556f65f7deb0d43bc0079bab174b837043ed80328aba6` (matches a12/a50 pin)
   - `libdg_aac.a` 1,384,316 B sha256 `20f965bc21d2f112f14832082a7f7b5316c133f6466d516460688bc393a712e1` (matches a50 build-info)

   Two full Orbis `drunken_goddess` builds succeeded (248/248 steps each, only
   third-party OpenGNM header warnings in the GNM=ON build):
   - **GNM=OFF**: 9,849,264 B sha256 `1a716930dbeb4256b28668e8899b1cfc8a880da951b5b5eb42aa50d2173ff8e2`;
     closure gate `openh264_ok=True`, `wels=True/True`, `ffmpeg_compiled=stub_false`, `gnm_ok=False`.
   - **GNM=ON** (OpenGNM `libopengnm.a` 440,932 B sha256 `fd82adff…5f749f`):
     10,142,496 B sha256 `30c7db2327fbcc4ffa92e3106716377b38f67f3743deb10507a17526b3117456`;
     closure gate `openh264_ok=True`, `wels=True/True`, `gnm_ok=True`; needed
     `libkernel.so libScePad.so libSceAudioOut.so libSceUserService.so libSceGnmDriver.so libSceVideoOut.so`.
   The GNM=ON ELF and its `ps4_runtime_ports.cpp.obj` (101,056 B) prove the
   integrated a33+a43 PS4 runtime wiring actually compiles and links:
   call relocations to `Ps4AudioRuntime::openWithCallback` (in `prepareTitle`)
   and `mixMovieAudio` (in `audioRenderCallback`), real log strings
   `movie audio path enabled: Mp4Demuxer + AAC-LC -> MovieAudioGrainFeeder -> Ps4AudioOutClock`
   and `PS4 audio runtime started (48000 Hz stereo, ...)`, defined symbols
   `WelsCreateDecoder/WelsDestroyDecoder`, `aacDecoder_{Open,ConfigRaw,Fill,DecodeFrame,Close,GetStreamInfo}`,
   `MovieAudioPlayback::{prepare,start,seek,renderFloat}`, `mixMovieAudio`,
   `Mp4MovieAudioPcmSource::{open,readPcm,seekTo}`, `Ps4RuntimePorts::tickBootVideo`,
   and 0 undefined aacDecoder/Wels symbols.

2. **Finding: GNM=OFF Orbis ELFs strip the whole runtime movie-audio wiring.**
   `ps4_runtime_ports.cpp:51-55` sets `constexpr bool kGnmCompiledIn = false`
   when `DG_PS4_GNM=0`, and `prepareTitle()` returns early at line 293
   `if (!kGnmCompiledIn)`. At `-O3` clang constant-folds the remainder of
   `prepareTitle` (audio open, input, `VideoService` + `video_config.movieAudioEnabled`,
   `movieAudio()` registration, shared logo/movie API) as unreachable. In the
   GNM=OFF object (60,768 B) there is no `openWithCallback`/`mixMovieAudio`
   reference and no movie-audio/input/audio log string; `prepareTitle` in the
   ELF is only ~0x270 B. Agent-50's runtime ELF (`a50_runtime.elf`, 9,806,760 B,
   sha256 `dc597d9af896fca994f9db0a07ea49272666903e183a71a416a09fd0f5b290fd`,
   built from owner `58eb89f8` + a50 wiring, no a43/a33) is also GNM=OFF:
   `MovieAudioPlayback`=0, `mixMovieAudio`=0, `tickBootVideo`=0, movie-audio/
   input/audio strings=0, while `openh264_ok=True`. **A GNM=OFF closure pass
   only proves decode-library symbol presence, not that the PS4 runtime calls
   the movie audio path.** Final release evidence must come from a GNM=ON build
   (or a GNM=OFF build where the GNM check is not compile-time dead, e.g.
   followed by real console run).

3. **Host build + real-media tests on the integrated tree** (Ninja, MinGW g++,
   `DG_VIDEO_ENABLE_AAC=ON`, `DG_VIDEO_ENABLE_OPENH264=ON`, `DG_VIDEO_ENABLE_FFMPEG=OFF`,
   pinned the same FDK-AAC 2.0.3 / OpenH264 sources+host libs):
   - Full host build 267/268 targets (last target no output; all executables linked).
   - 12/15 selected suites passed outright, including `dg_movie_audio_runtime_tests`,
     `dg_ps4_video_presentation_tests`, `dg_ps4_boot_logo_video_tests`,
     `dg_ps4_boot_logo_present_tests` (a33's 126-check EN/JP/SC present test),
     `dg_ps4_app_tests`, `dg_ps4_runtime_real_flow_tests`,
     `dg_ps4_runtime_engine_tests`, `dg_ps4_entry_real_flow_tests`,
     `dg_ps4_runtime_entry_flow_tests`, `dg_ps4_window_fallback_tests`,
     `dg_ps4_audio_runtime_tests`.
   - 3 suites initially failed only because I mis-pointed `DG_VIDEO_MOVIE_DIR`
     at the original extracted movies: those tests expect a prepared movie
     tree (`movie_*.mp4`, uniform720 edit list media_time=1024 → headTrim=2048),
     while originals have edit media_time=0 → headTrim=1024. With only
     `DG_VIDEO_ORIGINAL_DIR=C:/dgps4-a21/work/orig_video` set, all 3 pass
     (ctest 3/3, 0 failed, 80.4 s): `dg_video_ps4_tests` (76.8 s),
     `dg_movie_audio_source_tests` (3.2 s), `dg_movie_audio_playback_tests` (0.3 s).
   - Real original-media results (extracted 85 original `.mp4`, 484,012,981 B
     from `PUKEY_GODDESS_SHOT_TRICK-Windows.pak` via `tools/video/extract_videos.py`):
     - AAC source over all originals: `movies=85 withAudio=84 withoutAudio=1 logos=3
       totalFrames=16916800 totalAUs=16642 tailZeroFrames=0 seekComparisons=333
       logoPcmSha256=ca3949c3314757d852d583cf57f9c8bd7276e61bba0c37920c0420dfcc2b7ecc`.
     - `aac-original-movies`: 85 movies, 84 with audio, 1 without, `non_lc=0 failed=0`,
       16,642 AUs, 16,916,800 PCM frames, `hash64=57d6d32059f9047e`.
     - `ps4_openh264_original_movies`: all 85 original movies decoded through the
       PS4 OpenH264 hook path, `failed_movies=0 bframe_movies=1 frames_decoded=1665`
       (144.7 s on host).
     - `playback_originals`: logo 1,946,000 frames / 7,602 grains,
       sha256 `ca3949c3314757d852d583cf57f9c8bd7276e61bba0c37920c0420dfcc2b7ecc`.
     - `ps4_aac_edge_contracts` (owner aac_decoder): invalid ASC error
       `AAC: aacDecoder_ConfigRaw failed: AAC_DEC_UNKNOWN`, D3 small-buffer
       reject keeps AU5 bit-exact, D2 2-way/3-way split AUs recovered bit-exact.
   - Clean direct run of the three binaries with original-only env (see
     `clean_direct.log.txt`): `dg_video_ps4_tests.exe` exit 0 (85/85 original
     movies OpenH264-decoded, 1665 frames, `ps4_openh264_real_movies` skipped:
     no prepared `DG_VIDEO_MOVIE_DIR`), `dg_movie_audio_source_tests.exe` exit 0
     `checks=13316 failures=0` (`mp4_movie_audio_source_prepared` skipped),
     `dg_movie_audio_playback_tests.exe` exit 0 `checks=9721 failures=0`
     (`playback_prepared` skipped).

**Explicit limits (not claimed as done):** no PS4 hardware execution was
possible on agent-21's RDP — audio playback through `libSceAudioOut`, video
presentation through GNM/VideoOut, boot-logo playback on console, and the
prepared-movie (`movie_*.mp4`) fixture tests remain console/prepared-tree
PENDING. The integrated merge is a scratch tree, not pushed; owners/integrator
must resolve the owner-vs-a43 `Mp4MovieAudioPcmSource` API divergence.

## Findings

- **a43's `mixMovieAudio` / `MovieAudioPlayback` is real, not a stub.**
  `src/runtime/movie_audio_playback.cpp:127-154` skips null/unprepared sources,
  renders 256-frame grains through `MovieAudioPlayback::renderFloat`, sums into
  the mixer output and clamps to [-1, 1]; `renderFloat` emits silence without
  consuming PCM when not attached or the clock is unavailable.
  `ps4_runtime_ports.cpp:134-162` renders the d06 mixer then mixes the movie
  soundtrack inside the `Ps4AudioRuntime` callback (no allocation/logging).
  `VideoService` calls `movieAudio_.prepare/start/seek/stop/clearRepayment` in
  preload/play/seek/stop/resume (`video_service.cpp:501,571,714,729,936`).
- **GNM=OFF dead-code elimination is a verification trap** (details above).
  Agent-50's runtime ELF only demonstrates the lib-level decode closure; it
  cannot demonstrate that the PS4 runtime exercises the movie-audio hook. The
  GNM=ON ELF (`30c7db23…`) is the first integrated Orbis artifact that does.
- **Owner vs a43 `Mp4MovieAudioPcmSource` divergence**: two incompatible
  designs exist. Owner `58eb89f8` exposes an external-demuxer adapter with
  tests in `tests/video/movie_audio_source_tests.cpp`; a43 `a676018f` exposes a
  path-owning production source `Mp4MovieAudioPcmSource::open(mp4Path)` wired
  into `MovieAudioPlayback`/`VideoService` and tests in
  `tests/video/mp4_movie_audio_source_tests.cpp` + `tests/runtime/movie_audio_playback_tests.cpp`.
  I kept a43's files and CMake targets (owner's adapter tests are uncompiled in
  the integrated tree); the owner must decide the final API and drop the losing
  tests.
- **aac_decoder**: kept owner's `src/video/aac_decoder.{h,cpp}` in the merge
  (already includes a42's D1-D4/M1 fixes; differs from a43's copy only in these
  two files). `aac_decode_tests.cpp` passes both original and edge contracts;
  owner header lacks a42's public `aacFdkErrorName` helper (non-blocking).
- **a33/a13 conflict**: the 8 add/add files in `a6703a26` were a33's re-land of
  a13's shared-`VideoService` wiring on top of the owner; resolved `--theirs`
  and verified a33's boot-logo tick/`tickBootVideo` is present in both ELFs and
  `dg_ps4_boot_logo_present_tests` passes.
- No placeholder/TODO/stub markers found in the merged
  `movie_audio_playback.{h,cpp}` / `mp4_movie_audio_source.{h,cpp}`; FFmpeg hook
  stays deliberately `stub_false` while OpenH264 is compiled true.

## Changes

- No product code changes on this branch (verification/helper slice only).
- Added evidence under `reports/evidence/fix05/agent21/`:
  - `orbis_builds.txt` — exact CMake/Ninja commands, ELF hashes/sizes, closure
    gate results, GNM=OFF dead-code proof, a50 ELF comparison, symbol/string excerpts.
  - `closure_gnm_off.json`, `closure_gnm_on.json` — full closure-gate JSON.
  - `orbis_symbols.txt` — defined symbol excerpts for both Orbis ELFs.
  - `merge_resolution.md` — integration commits, conflict resolutions, cross-review notes.
  - `original_media.txt` — extracted original movie hashes and original-mode decode results.
  - `orbis_build_gnm_off.log.txt`, `orbis_build_gnm_on.log.txt` — full Orbis build logs.
  - `host_tests_original_only.log.txt` — corrected clean ctest run (3/3 pass).
  - `host_tests_initial_misconfig.log.txt` — first run with mis-pointed
    `DG_VIDEO_MOVIE_DIR` (documents the prepared-fixture failures and all
    original-mode passes).
  - `clean_direct.log.txt` — direct run of the 3 test binaries with original-only env.
- Added this report `reports/helpers/fix05-agent-21.md`.

## Verification

Environment: Windows RDP agent-21, LLVM/Clang 20.1.8 (`C:\Program Files\LLVM\bin`),
OpenOrbis toolchain `C:\dgps4-a21\work\tc\OpenOrbis\PS4Toolchain`, MinGW g++
`C:/mingw64/bin/g++.exe`, Ninja, Python 3.12. All commands and outputs are in
the evidence files above.

Commands (summary):
```
# Orbis libs (independent rebuild)
python scripts/ps4/ci/build_openh264.py ...   -> work/orbis_oh264/libdg_openh264.a  b6b52ad1...
python scripts/ps4/ci/build_aac.py ...        -> work/orbis_aac/libdg_aac.a        20f965bc...

# Orbis builds of integrated tree (work/integ @ 3da2e1d4)
cmake -S integ -B orbis-integ-build ... -DDG_RENDER_PS4_GNM=OFF ... && cmake --build orbis-integ-build --target drunken_goddess
  -> 1a716930...  check_elf_decode_closure.py: openh264_ok=True gnm_ok=False
cmake -S integ -B orbis-integ-gnm ... -DDG_RENDER_PS4_GNM=ON ... && cmake --build orbis-integ-gnm --target drunken_goddess
  -> 30c7db23...  check_elf_decode_closure.py: openh264_ok=True gnm_ok=True

# Host build + tests (work/integ-build-host)
cmake --build integ-build-host -j 4
$env:DG_VIDEO_ORIGINAL_DIR='C:/dgps4-a21/work/orig_video'
ctest --test-dir integ-build-host -R "^(dg_video_ps4_tests|dg_movie_audio_source_tests|dg_movie_audio_playback_tests)$"
  -> 3/3 passed (80.39 s)
```

Observed verification results:
- Orbis GNM=OFF build: 248/248 steps OK; closure `openh264_ok=True gnm_ok=False`;
  ELF sha256 `1a716930dbeb4256b28668e8899b1cfc8a880da951b5b5eb42aa50d2173ff8e2`.
- Orbis GNM=ON build: 248/248 steps OK; closure `openh264_ok=True gnm_ok=True`;
  ELF sha256 `30c7db2327fbcc4ffa92e3106716377b38f67f3743deb10507a17526b3117456`;
  `ps4_runtime_ports.cpp.obj` PLT32 relocations to `openWithCallback` and
  `mixMovieAudio`, real "movie audio path enabled…" / "PS4 audio runtime started…"
  strings; defined `WelsCreateDecoder/Destroy`, all 6 `aacDecoder_*`, all
  `MovieAudioPlayback` / `Mp4MovieAudioPcmSource` / `mixMovieAudio` /
  `tickBootVideo` symbols; 0 undefined aacDecoder/Wels symbols.
- Host: 12/15 selected suites pass on first run (details above); after fixing
  env, `dg_video_ps4_tests`, `dg_movie_audio_source_tests`,
  `dg_movie_audio_playback_tests` all pass (ctest 3/3, 0 failures; direct run:
  exits 0/0/0, `checks=13316 failures=0` and `checks=9721 failures=0` for the
  two audio suites; prepared modes skipped without `DG_VIDEO_MOVIE_DIR`).
- Original decode: 85/85 original movies AAC-decoded (`failed=0`, 16,642 AUs,
  16,916,800 PCM frames), 85/85 original movies OpenH264-decoded
  (`failed_movies=0`, 1,665 sampled frames), logo PCM sha256
  `ca3949c3314757d852d583cf57f9c8bd7276e61bba0c37920c0420dfcc2b7ecc`.
- Not verified: console hardware execution (audio/video/GNM output), prepared
  movie tree tests (`movie_*.mp4` absent on this RDP).

## Handoff / Next steps

- Owner/integrator: decide the canonical `Mp4MovieAudioPcmSource` API (owner
  adapter vs a43 path-owning production source); drop the uncompiled
  `movie_audio_source_tests.cpp` if a43's source is final.
- Release/CI gate owner: require a **GNM=ON** Orbis ELF check (or a check that
  greps the ELF for `Ps4RuntimePorts` → `openWithCallback`/`mixMovieAudio`
  references + the movie-audio log string) before marking decode closure done;
  a GNM=OFF closure pass does not prove the runtime movie-audio path. Consider
  making `prepareTitle`'s GNM guard runtime-evaluated or moving the audio/input/
  video init before it if GNM=OFF builds must keep the wiring testable.
- Agent-50: rebuild `out-full` with the integrated a33+a43 stack and report the
  GNM=ON ELF hash/closure; current a50 runtime ELF `dc597d9a…` predates a43/a33.
- Console tester: verify boot-logo/movie audio+video on PS4 hardware (AudioOut
  callback, GNM present, A/V sync) — console-PENDING on agent-21.
