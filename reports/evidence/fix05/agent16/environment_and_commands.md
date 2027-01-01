# fix05 helper agent-16 — environment, merge composition and exact commands

## Branch / commit
- Branch pushed: `agent-16/help-fix05`
- Merge commit: `2883ee6d` (parents `50a60f91d1048e391db64719284f6ea66a3406f2`
  = agent-2 final-integration candidate; `6dc344888f2e132354b2a4cd33d91ac6669bfed2`
  = agent-39 movie-command routing; merge base `58eb89f8` = owner `agent-44/fix05`).
- Composition: `50a60f91` = owner `58eb89f8` + a50 `9bf32356` (FDK-AAC Orbis
  closure) + a33 `d78ed761` (boot-logo presentation tick F1) + a43 `a676018f`
  (movie audio playback path, path-based `Mp4MovieAudioPcmSource`,
  `MovieAudioPlayback`, `VideoService::movieAudioEnabled`, PS4
  `Ps4AudioRuntime::openWithCallback` render callback). `6dc34488` adds
  `MoviePresentationService` (recovered EventScript movie commands and movie
  waits routed through the single `VideoService`), EventRouter capability
  filter truthfulness, and `story_run_policy()` `auto_resume_external=false`.
- Only conflict: `tests/ps4_app/CMakeLists.txt` (a33 `dg_ps4_boot_logo_present_tests`
  block vs a39 `dg_ps4_movie_command_routing_tests` block). Resolved by closing
  a33's `if(NOT DG_TARGET_PS4)` with `endif()` and keeping both test targets.
  Diff saved in `cmake_conflict_resolution.diff`.
- Diff vs `50a60f91`: 11 files, 1993 insertions, 4 deletions (`diff_stat_vs_a2.txt`),
  i.e. only a39's files + 2 CMake lines.
- RDP workspace `C:\dgps4-a16\repo` stayed anchored at the merge commit; build
  directory `C:\dgps4-a16\work\fix05_a16_build` is a separate host build.

## Tools (observed)
- MinGW-w64 `g++ (x86_64-posix-seh-rev2, Built by MinGW-Builds project) 14.2.0`
- CMake 3.31.6, Ninja 1.13.2, Windows host, 4 logical processors
- Python 3.12 (fleet scripts only)

## Host libraries (copied from peer agent-39's verified builds, hashes match a2's report)
- `libdg_openh264.a` (OpenH264 v2.6.0, pinned commit
  `652bdb7719f30b52b08e506645a7322ff1b2cc6f`): 586,634 B sha256
  `a3fe5980000321662d3c3baabe3454ca992315cf4fad069473d7c31115fa0c73`
- `libdg_aac.a` (FDK-AAC v2.0.3): 1,241,074 B sha256
  `0e28f4d5e7c3b96d1f4c2c5711f9449bcdad4d384961897ca4a7a973695ffb2e`
- Headers: `C:/dgps4-a16/work/fix05_a16_libs/openh264/codec/api/wels`,
  `C:/dgps4-a16/work/fix05_a16_libs/fdk-aac/libAACdec/include`

## Media fixtures
- Originals (`DG_VIDEO_ORIGINAL_DIR=C:\dgps4-a16\work\fix05_a16_originals`):
  85 extracted original movies, 484,012,981 B (Event, Fam, Logo, Player).
- Prepared uniform720 pack (`DG_VIDEO_MOVIE_DIR=C:\dgps4-a16\work\fix05_a16_prepared`):
  85 `movie_*.mp4`, 118,386,369 B.
- FFmpeg PCM goldens (`DG_MOVIE_AUDIO_PCM_DIR=C:\dgps4-a16\work\fix05_a16_pcm`):
  `logo_en/jp/sc.s16le` sha256 `4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc`;
  `movie0.s16le` sha256 `6c723ebf7fe7876c11a4f5b6703c794f060a612ff1c6f816ec2f0ac79ae97a1c`.
- Boot logo real decode env: `DG_FIX05_LOGO_MP4=C:\dgps4-a16\work\fix05_a16_originals\Logo\T_PRERENDER_OP_EN.mp4`.

## Configure / build (exact)
```powershell
$env:PATH = "C:\mingw64\bin;C:\Program Files\CMake\bin;C:\ProgramData\chocolatey\bin;$env:PATH"
cmake -S C:/dgps4-a16/repo -B C:/dgps4-a16/work/fix05_a16_build -G Ninja `
  -DCMAKE_BUILD_TYPE=Release `
  -DCMAKE_C_COMPILER=C:/mingw64/bin/gcc.exe `
  -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe `
  -DDG_BUILD_TESTS=ON -DDG_VIDEO_ENABLE_FFMPEG=OFF `
  -DDG_VIDEO_ENABLE_OPENH264=ON `
  -DDG_OPENH264_INCLUDE_DIR=C:/dgps4-a16/work/fix05_a16_libs/openh264/codec/api/wels `
  -DDG_OPENH264_LIBRARY=C:/dgps4-a16/work/fix05_a16_libs/libdg_openh264.a `
  -DDG_VIDEO_ENABLE_AAC=ON `
  -DDG_AAC_INCLUDE_DIR=C:/dgps4-a16/work/fix05_a16_libs/fdk-aac/libAACdec/include `
  -DDG_AAC_LIBRARY=C:/dgps4-a16/work/fix05_a16_libs/libdg_aac.a
cmake --build C:/dgps4-a16/work/fix05_a16_build --target <targets>
```
Configure reported: `OpenH264 software decode hook enabled`, `FDK-AAC software
audio decoder enabled`, `drunken_goddess 0.1.0: cxx_std=20 target_ps4=OFF tests=ON`.

## Tests run (from `C:\dgps4-a16\work\fix05_a16_build`, env as above)
- `.\bin\dg_ps4_movie_command_routing_tests.exe` -> PASS checks=799
- `.\bin\dg_event_runtime_tests.exe` -> 91 test(s) run, 0 failed
- `.\bin\dg_ps4_runtime_engine_tests.exe` -> PASS
- `.\bin\dg_ps4_boot_logo_video_tests.exe` -> PASS checks=168
- `.\bin\dg_ps4_boot_logo_present_tests.exe` -> PASS checks=126
- `.\bin\dg_movie_audio_playback_tests.exe` -> checks=9780 failures=0
- `.\bin\dg_movie_audio_source_tests.exe` -> checks=72804 failures=0
- `.\bin\dg_movie_audio_tests.exe` -> PASS 2755 checks, 0 failures
- `.\bin\dg_movie_audio_runtime_tests.exe` -> PASS 35 checks, 0 failures
- `.\bin\dg_video_tests.exe` -> PASS: 1117 checks
- `.\bin\dg_ps4_video_presentation_tests.exe` -> 683 checks, 0 failures
- `.\bin\dg_runtime_tests.exe` -> ALL TESTS PASSED
- `.\bin\dg_ps4_app_tests.exe` -> all checks passed
- `.\bin\dg_ps4_entry_real_flow_tests.exe` -> PASS
- `.\bin\dg_video_ps4_tests.exe` -> see `dg_video_ps4_tests.log`
