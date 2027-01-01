# fix05 agent-2 — exact commands and observed outputs (host + Orbis closure)

Scratch root: `C:\dgps4-a2\work\fix05_agent2` (W). Repo: `C:\dgps4-a2\repo` @
`agent-2/help-fix05` (fbdaa15a + this report commit). Shell: Git Bash
(`C:\Program Files\Git\bin\bash.exe`, MINGW64_NT-10.0-20348).

## Candidate branch composition

- base: `origin/agent-44/fix05` @ 58eb89f8 (owner: AAC wrapper rewrite + adapter)
- merged `origin/agent-50/help-fix05` @ 9bf32356 (FDK-AAC Orbis closure in PS4
  build scripts/workflow/validator/reproduce)
- cherry-picked a33 d78ed761 -> b275d472 (boot-logo presentation tick fix)
- cherry-picked a43 a676018f -> fbdaa15a (movie audio playback path, VideoService
  movieAudioEnabled lifecycle, PS4 openWithCallback render, path-based
  `src/video/mp4_movie_audio_source.{h,cpp}` + tests). Conflict resolution:
  kept a43 `src/video/mp4_movie_audio_source.{h,cpp}` and
  `tests/video/mp4_movie_audio_source_tests.cpp`; removed the owner's duplicate
  `tests/video/movie_audio_source_tests.cpp`; root CMakeLists
  `dg_movie_audio_source_tests` builds `tests/video/mp4_movie_audio_source_tests.cpp`;
  `dg_movie_audio_playback_tests` kept. No conflict markers.
- NOT included: a42 75ef9698 (a47 recommendation: keep owner AAC wrapper rewrite).

## Tool versions

- MinGW g++ 14.2.0 (x86_64-posix-seh-rev2), CMake 3.31.6, Ninja 1.13.2
- LLVM clang/clang++ 20.1.8, ld.lld 20.1.8, llvm-ar/llvm-ranlib (C:\Program Files\LLVM\bin)
- OpenOrbis v0.5.4 (install-openorbis-ci.sh; tar sha256 3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526)
- glslang 16.7.0 windows-x64 (zip sha256 33ac52645145fe2f31f4d7bd451d9b5b8843a38d43efb8945aab49cc9fe28ae1)
- FFmpeg 9.1-essentials_build (zip sha256 b9bbbb3acece000cbeec994f856649354e52c773807841e78908374b24d658fd)
- Python 3.12.10 (PyYAML 6.0.5, Mako 1.4.3 installed for build_psbc.py)
- OpenH264 v2.6.0 pinned commit 652bdb7719f30b52b08e506645a7322ff1b2cc6f
- FDK-AAC v2.0.3 (upstream tag v2.0.3)

## Source / assets preparation

```bash
# pinned sources + toolchain
export OPENORBIS_ROOT=$W/openorbis
export OPENH264_SRC=$W/prefix/openh264-2.6.0
export AAC_SRC=$W/prefix/fdk-aac-2.0.3
bash scripts/ps4/ci/fetch-openh264-ci.sh
bash scripts/ps4/ci/fetch-aac-ci.sh
bash scripts/ps4/ci/install-openorbis-ci.sh
```

Original movies extracted (85 files, 484,012,981 B) with
`tools/video/extract_videos.py` (`--ffprobe/--ffmpeg` supplied) into
`$W/orig_videos/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Movie/...`.
Prepared uniform720 pack (85 outputs, 118,386,369 B) with
`tools/ps4/prepare_movies.py --policy uniform720` into `$W/prepared_720/movies`
(manifest sha256 3fed24fa17b9d0b4622b4e73de63fa20211fa70c4524df64f9e2a38dd0a60ce9,
pack_digest_sha256 a670e0887376326a3bc8139589a1eeeff7ec25889ed30a5a04a59cb0788feaaa).

Independent FFmpeg PCM goldens (`ffmpeg -v error -y -i <orig mp4> -map 0:a:0 -f s16le -acodec pcm_s16le out.s16le`):
- `logo_en/jp/sc.s16le` 7,784,000 B sha256 4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc (1,946,000 stereo frames)
- `movie0.s16le` 208,000 B sha256 6c723ebf7fe7876c11a4f5b6703c794f060a612ff1c6f816ec2f0ac79ae97a1c (52,000 frames)

## Host libraries (real pinned OpenH264 + FDK-AAC, MinGW g++)

```bash
python scripts/ps4/ci/build_openh264.py --variant host --src $W/prefix/openh264-2.6.0 --out-dir $W/host/openh264 --cxx g++ --ar ar --jobs 8
python scripts/ps4/ci/build_aac.py     --variant host --src $W/prefix/fdk-aac-2.0.3  --out-dir $W/host/aac     --cxx g++ --ar ar --jobs 8
```
- `$W/host/openh264/libdg_openh264.a` 586,634 B sha256 a3fe5980000321662d3c3baabe3454ca992315cf4fad069473d7c31115fa0c73
- `$W/host/aac/libdg_aac.a` 1,241,074 B sha256 0e28f4d5e7c3b96d1f4c2c5711f9449bcdad4d384961897ca4a7a973695ffb2e

## Host configure/build (Ninja, MinGW g++)

```bash
cmake -S /c/dgps4-a2/repo -B $W/build_host -G Ninja \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_C_COMPILER=C:/mingw64/bin/gcc.exe \
  -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe \
  -DDG_BUILD_TESTS=ON -DDG_VIDEO_ENABLE_FFMPEG=OFF \
  -DDG_VIDEO_ENABLE_OPENH264=ON \
  -DDG_OPENH264_INCLUDE_DIR=$W/prefix/openh264-2.6.0/codec/api/wels \
  -DDG_OPENH264_LIBRARY=$W/host/openh264/libdg_openh264.a \
  -DDG_VIDEO_ENABLE_AAC=ON \
  -DDG_AAC_INCLUDE_DIR=$W/prefix/fdk-aac-2.0.3 \
  -DDG_AAC_LIBRARY=$W/host/aac/libdg_aac.a
cmake --build $W/build_host --target dg_video_tests dg_movie_audio_tests \
  dg_movie_audio_source_tests dg_movie_audio_runtime_tests \
  dg_movie_audio_playback_tests dg_runtime_tests \
  dg_ps4_video_presentation_tests dg_ps4_boot_logo_video_tests \
  dg_ps4_boot_logo_present_tests dg_video_ps4_tests -j 8
```

## Host test environment and results

```bash
export DG_VIDEO_ORIGINAL_DIR=$W/orig_videos
export DG_VIDEO_MOVIE_DIR=$W/prepared_720/movies
export DG_MOVIE_AUDIO_PCM_DIR=$W/ffmpeg_pcm
export DG_FIX05_LOGO_MP4=$W/orig_videos/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Movie/Logo/T_PRERENDER_OP_EN.mp4
export DG_VIDEO_ENABLE_OPENH264=ON
```

| suite | rc | observed result |
|---|---|---|
| dg_video_tests | 0 | PASS: 1117 checks |
| dg_movie_audio_tests | 0 | PASS 2755 checks, 0 failures (+ real logo/movie0 goldens) |
| dg_movie_audio_source_tests | 0 | checks=72804 failures=0 (85 originals: 84 audio/1 no-audio, 16,916,800 frames, 16,642 AUs, 333 seeks, logoPcmSha256 ca3949c3…; prepared 85/84, 336 seeks) |
| dg_movie_audio_runtime_tests | 0 | PASS 35 checks, 0 failures (7602 blocks, 1,946,112 hw frames, 1,946,000 pcm, 0 mismatches) |
| dg_movie_audio_playback_tests | 0 | checks=9780 failures=0 (prepared movie_00/01/68 FNV 65f1b509…/a2d00c69…/b0ce52ee…; originals logo sha256 ca3949c3…) |
| dg_runtime_tests | 0 | checks=6694; ALL TESTS PASSED |
| dg_ps4_video_presentation_tests | 0 | Summary: 683 checks, 0 failures |
| dg_ps4_boot_logo_video_tests | 0 | PASS checks=168 (real logo backend=ps4-openh264-software-decode 1920x1080 24fps 973f 40.5417s presented=973 uploads=973 frame0_rgba 32731f4b… last d7489c5f…) |
| dg_ps4_boot_logo_present_tests | 0 | PASS checks=126 (presents=2433 skips=0 service_frames=962 dropped=11 last_frame=972 mid 2304/2304 nonblack final 0/2304) |
| dg_video_ps4_tests | 0 | PASS 24002 checks (aac-original-movies 85/84/1 failed=0 AUs=16642 frames=16916800; real-movies 85 failed=0 frames=8811; original-movies 85 failed=0 bframe_movies=1) |

Full logs kept in `$W/logs/`; compact excerpts in `host_tests_summary.txt` and
`host_tests_details.txt`.

## PS4 Orbis build (GNM ON + OpenH264 ON + FDK-AAC ON)

```bash
export OO_PS4_TOOLCHAIN=$W/openorbis
export PS4_OUT_DIR=$W/out-runtime
export PS4_BUILD_ROOT=$W/build-runtime
export PS4_RENDER_PS4_GNM=ON
export PS4_JOBS=8
export OPENH264_SRC=$W/prefix/openh264-2.6.0
export AAC_SRC=$W/prefix/fdk-aac-2.0.3
export GLSLANG_ROOT=$W/glslang/x
export PS4_PSBC_WORK=$W/psbc-work
export PS4_PSBC_DIST=$W/psbc-dist
bash scripts/ps4/ci/build-ps4-runtime.sh
```

Observed: exit 0; `[ps4-runtime] runtime ELF/OELF/eboot + fake PKG complete
(28 pkg_validate checks OK)`.

- `drunken_goddess.elf` 10,142,496 B sha256 91a2b60599faafade289b5dde63567eb12b27d7fd584768424f6c9d92be01163
- `drunken_goddess.oelf` 10,391,728 B sha256 7a78ef4808fdfbef579234960d0fb6190121722e2094fc29a82bbb638361f183
- `drunken_goddess.eboot.bin` 8,330,032 B sha256 072eed7f275b338be7078e6693ebb4ad9b29971068fbaa3fd876d422f2bdadb5
- `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` 10,944,512 B sha256 54e3606d47dcbf5e8a00f5cbd3370f5bad87899d259f905013eca2beb57a2ccf
- `libdg_openh264_orbis.a` 680,894 B sha256 b6b52ad12010a8a990d556f65f7deb0d43bc0079bab174b837043ed80328aba6
- `libdg_aac_orbis.a` 1,384,316 B sha256 20f965bc21d2f112f14832082a7f7b5316c133f6466d516460688bc393a712e1
- `libopengnm.a` 440,932 B sha256 fd82adff011490d6e279b05736dfbb92153c6a0fec82696b27ff31716f5f749f (OpenGNM 4b295ca54c82c83acf308d1c646a2dfa9ae57350, 27 sources)
- `opengnm-psbc.exe` 91,375,733 B sha256 a73f75596c79f452e5e448d8d9f5e8cb7370544fb5fdf1b9bf63d0baa2fdfdd8
- 7 PS4 shader binaries validated for target=base, manifest sha256 8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2
- configure log confirms: OpenH264 software decode hook enabled; FDK-AAC software
  audio decoder enabled; OpenOrbis VideoOut backend enabled; build-info
  `render_ps4_gnm=ON`, `gnm_backend=opengnm`, `shaders_console_path=/app0/assets/shaders`.
- Orbis compile log confirms these TUs compiled for PS4 (x86_64-pc-freebsd12-elf):
  `mp4_movie_audio_source.cpp`, `aac_decoder.cpp`, `mp4_demuxer.cpp`,
  `ps4_openh264_hook.cpp`, `movie_audio_playback.cpp`, `video_service.cpp`,
  `boot_logo_video_backend.cpp`, `ps4_runtime_ports.cpp` (`[242/248]`), link
  `bin/drunken_goddess` (`[248/248]`).

## ELF closure check

```bash
python -X utf8 $W/scripts/check_elf_decode_closure.py $W/out-runtime/drunken_goddess.elf \
  --require-openh264 --require-gnm --json-out $W/elf_closure_a2.json
# rc=0:
# bytes=10142496 sha256=91a2b605... openh264_compiled=compiled_true
# openh264_create=non_stub_other ffmpeg_compiled=stub_false wels=True/True
# openh264_ok=True gnm_ok=True
```

Independent direct checks (`readelf -sW`, `objdump -d`): see
`elf_decode_xrefs.txt`. 18 direct call xrefs into decode libraries:
- AacDecoder::Impl::openHandle -> aacDecoder_Open / SetParam / ConfigRaw / Close
- AacDecoder::Impl::tryDecode / replayHistory -> aacDecoder_Fill + aacDecoder_DecodeFrame
- OpenH264DecodeHook::open / resetDecoder -> WelsCreateDecoder + WelsDestroyDecoder
- createPs4OpenH264DecodeHook constructs the 0x270-byte vtable hook; the
  8-byte `ps4OpenH264HookCompiled()` returns 1 (`b0 01`); FFmpeg hook remains
  the intended OFF stub (`31 c0`, null writer).
