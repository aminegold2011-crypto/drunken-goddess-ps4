# fix05 agent-47 round 5 — exact commands and observed outputs

Fresh RDP after the round-4 provider free-limit; round-3 artifacts were restored
from git, round-4 scratch dirs were not. Everything below was re-run from the
restored repo/origin state on 2027-01-01.

## Candidate under test

- `agent-2/help-fix05` @ `50a60f91` (`origin/agent-2/help-fix05`): owner
  `agent-44/fix05` @ `58eb89f8` + a50 `9bf32356` (FDK-AAC Orbis closure) +
  a33 `b275d472` (boot-logo presentation tick fix) + a43 `fbdaa15a` (movie
  audio path).
- merged `origin/agent-39/help-fix05` @ `6dc34488` (movie command routing:
  `MoviePresentationService`, EventRouter capability filter, recovered comic
  aliases, `story_run_policy.auto_resume_external=false`, routing tests).
- agent-47 merge commit: `23eab0b6c73f28cd9cfb57156515764f7dc6727b`
  (`Merge commit '6dc34488' into a47/r5-dryrun`; tree `28b90261...`).
  Only conflict: `tests/ps4_app/CMakeLists.txt`; resolved by keeping both
  `dg_ps4_boot_logo_present_tests` (a33) and `dg_ps4_movie_command_routing_tests`
  (a39).
- Independent cross-check: `origin/agent-16/help-fix05` @ `923f2ab5`
  (`2883ee6d` merge of the same two parents). `git diff 923f2ab5 23eab0b6
  --stat` = only the 7 a16 report/evidence files (source trees identical).

## Toolchain / environment

- Windows Server, Git Bash (`MINGW64_NT-10.0-20348`), 4 logical CPUs.
- git 2.56.1.windows.2; MinGW g++ 14.2.0 (x86_64-posix-seh-rev2);
  clang 20.1.8; cmake 3.31.6; ninja 1.13.2; Python 3.12.10.
- OpenH264 v2.6.0 pinned source (fetch-openh264-ci.sh, commit
  `652bdb7719f30b52b08e506645a7322ff1b2cc6f`); FDK-AAC v2.0.3 pinned source
  (fetch-aac-ci.sh).
- Host libs built with `scripts/ps4/ci/build_openh264.py --variant host` and
  `build_aac.py --variant host`:
  - `libdg_openh264.a` 586,634 B sha256 `a3fe5980000321662d3c3baabe3454ca992315cf4fad069473d7c31115fa0c73`
  - `libdg_aac.a` 1,241,074 B sha256 `0e28f4d5e7c3b96d1f4c2c5711f9449bcdad4d384961897ca4a7a973695ffb2e`
    (identical to a2/a47 round-2 hashes).
- OpenOrbis v0.5.4 installed by `scripts/ps4/ci/install-openorbis-ci.sh`
  (`OPENORBIS_ROOT=.../r5/openorbis`, archive sha256 `3c7cd5bb...`).
- glslang 16.7.0 Windows x64 release zip sha256
  `33ac52645145fe2f31f4d7bd451d9b5b8843a38d43efb8945aab49cc9fe28ae1`
  (`C:\dgps4-a47\work\fix05\r5\glslang\x\bin\glslang.exe`); PyYAML + Mako
  installed for `scripts/ps4/opengnm/build_psbc.py`.
- Original movies restored at
  `C:\dgps4-a47\work\fix05\original_movies\PUKEY_GODDESS_SHOT_TRICK\Content\Bacchus\Movie`
  (85 `.mp4`). `C:\dgps4-cache\original` does not exist on this fresh RDP.
- FFmpeg 9.0.2 (imageio-ffmpeg binary) used to produce FFmpeg-reference PCM:
  `logo_en/jp/sc.s16le` 7,784,000 B sha256
  `4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc`,
  `movie0.s16le` 208,000 B sha256
  `6c723ebf7fe7876c11a4f5b6703c794f060a612ff1c6f816ec2f0ac79ae97a1c`.

## Host configure / build

```bash
cmake -S <wt-a47-r5-dryrun> -B .../r5/build-host -G Ninja \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_C_COMPILER=C:/mingw64/bin/gcc.exe \
  -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe \
  -DDG_BUILD_TESTS=ON -DDG_VIDEO_ENABLE_FFMPEG=OFF \
  -DDG_VIDEO_ENABLE_OPENH264=ON \
  -DDG_OPENH264_INCLUDE_DIR=.../r5/prefix/openh264-2.6.0/codec/api/wels \
  -DDG_OPENH264_LIBRARY=.../r5/host/openh264/libdg_openh264.a \
  -DDG_VIDEO_ENABLE_AAC=ON \
  -DDG_AAC_INCLUDE_DIR=.../r5/prefix/fdk-aac-2.0.3 \
  -DDG_AAC_LIBRARY=.../r5/host/aac/libdg_aac.a
cmake --build .../r5/build-host --target dg_video_tests dg_movie_audio_tests \
  dg_movie_audio_source_tests dg_movie_audio_runtime_tests \
  dg_movie_audio_playback_tests dg_runtime_tests \
  dg_ps4_video_presentation_tests dg_ps4_boot_logo_video_tests \
  dg_ps4_boot_logo_present_tests dg_video_ps4_tests \
  dg_ps4_movie_command_routing_tests dg_ps4_runtime_engine_tests \
  dg_ps4_app_tests dg_story_tests -j 4
```

Configure log confirms:
- `-- dg_video: OpenH264 software decode hook enabled (C:/dgps4-a47/work/fix05/r5/prefix/openh264-2.6.0/codec/api/wels)`
- `-- dg_video: FDK-AAC software audio decoder enabled (...)`
- FFmpeg OFF (`-DDG_VIDEO_ENABLE_FFMPEG=OFF`); build 284/284 rc=0.

## Host test environment

```bash
export DG_VIDEO_ORIGINAL_DIR='C:\dgps4-a47\work\fix05\original_movies\PUKEY_GODDESS_SHOT_TRICK\Content'
export DG_MOVIE_AUDIO_PCM_DIR='C:/dgps4-a47/work/fix05/r5/pcm'
export DG_FIX05_LOGO_MP4='C:\dgps4-a47\work\fix05\original_movies\PUKEY_GODDESS_SHOT_TRICK\Content\Bacchus\Movie\Logo\T_PRERENDER_OP_EN.mp4'
unset DG_VIDEO_MOVIE_DIR   # prepared 720p pack was not restored on this fresh RDP
```

All 14 suites ran to exit code 0; see `host_tests_summary.txt` and
`host_details_excerpt.txt`. `DG_VIDEO_MOVIE_DIR`-gated prepared-pack subtests
therefore report `skipped` (not failed); all original-media paths ran.

## PS4 Orbis build (GNM ON + OpenH264 + FDK-AAC)

```bash
export OO_PS4_TOOLCHAIN=.../r5/openorbis
export PS4_OUT_DIR=.../r5/out-runtime
export PS4_BUILD_ROOT=.../r5/build-runtime
export PS4_RENDER_PS4_GNM=ON
export PS4_JOBS=4
export OPENH264_SRC=.../r5/prefix/openh264-2.6.0
export AAC_SRC=.../r5/prefix/fdk-aac-2.0.3
export GLSLANG_ROOT=.../r5/glslang/x
export PS4_PSBC_WORK=.../r5/psbc-work
export PS4_PSBC_DIST=.../r5/psbc-dist
bash scripts/ps4/ci/build-ps4-runtime.sh
```

Result and artifact hashes are recorded in `elf_closure.txt` and the report.
