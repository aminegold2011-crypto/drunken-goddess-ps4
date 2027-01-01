# fix05 — Implement real PS4 video decode backend (replace video decode stubs) + movie playback parity check

**Owner:** agent-44 · **Branch:** `agent-44/fix05` · **Base:** `origin/agent-44/fix05` @ `58eb89f8`

## Summary

Replaced the software video-decode stub path with a real PS4-compatible software
decode stack built from pinned upstream sources and wired it through the
production PS4 runtime, then verified the full movie/boot-logo playback path on
the 85 original game movies and on the prepared uniform720 pack:

* **Video:** OpenH264 v2.6.0 H.264 decoder behind the real `createPs4OpenH264DecodeHook`
  (backend marker `ps4-openh264-software-decode`), compiled into both host and
  Orbis builds (`DG_VIDEO_ENABLE_OPENH264=ON`). The FFmpeg hook remains the
  intentional OFF stub (`ps4FfmpegHookCompiled()` returns false).
* **Audio:** FDK-AAC v2.0.3 AAC-LC decoder (`AacDecoder` wrapper over
  `aacDecoder_Open/SetParam/ConfigRaw/Fill/DecodeFrame/Close`) with production
  Orbis build closure (a50).
* **Movie audio playback path:** `Mp4MovieAudioPcmSource` (in-tree `Mp4Demuxer` +
  `AacDecoder`; path-based API) → `MovieAudioPlayback` / `mixMovieAudio` →
  `VideoService` lifecycle hooks → PS4 `openWithCallback` AudioOut render
  callback feeding `Ps4AudioOutClock`. Kept exactly one source API (the a43
  path-based one, per a2/a47; the adapted owner-adapter variant was proven
  Orbis-buildable by a55 r2 but is not integrated).
* **Boot-logo presentation fix (a33):** `shared_video_tick` now calls
  `tickBootVideo`, driving the decoded logo through the single
  `Ps4VideoPresentation`/`Ps4VideoPresenter`.
* **Recovered movie-command routing (a39):** new `MoviePresentationService`
  (`PresentationService` + `DialogueService`) + `EventRouter` capability filter +
  `ScriptRunPolicy::auto_resume_external = false`; recovered `Movie` commands and
  movie waits now reach the single shared `VideoService` instead of being
  unrouted and auto-resumed.
* **Tests integrated:** a26 end-to-end boot-logo A/V test (round 2: 772 checks,
  localized EN/JP/SC logos, jitter) and a48 end-to-end A/V parity harness
  (`dg_fix05_av_parity_tests` 844 checks + Python orchestrator 231 checks
  against independent FFmpeg 9.1 PCM/RGBA goldens).
* **Loop-wrap A/V fix (a12 r2):** on a looped `VideoService` movie with the PS4
  audio clock, the PCM source now restarts at the clip-local loop position and
  clears clock underrun debt + pending feeder repayment (`Ps4AudioOutClock::clearDebt()`),
  eliminating the lap-2 A/V offset (−10.67 ms → +39.00 ms in the regression vs
  0 frames on all 150 measured grains after the fix).

**Console status:** host tests and the Orbis cross-build/ELF closure are
verified. Real PS4 boot, `libSceGnmDriver` presentation/scanout, real
`libSceAudioOut` callback scheduling, packaged movie media playback and console
decode performance are **PENDING** (no PS4 hardware in this environment; the
app0 runtime fixture contains shaders only).

## Findings

### Original media inventory (extracted from the original pak, never committed)

`tools/video/extract_videos.py` extracted **85** original movies
(484,012,981 B) into `work/fix05/orig_videos/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Movie/`:
resolutions 1320x600 ×1, 1920x1080 ×18, 2560x1440 ×66; 84 AAC-LC 48 kHz stereo
tracks + 1 file with no audio track (`Fam/T_FAM_RULE_CUTIN.mp4`); fps 24 ×75,
30 ×10; one B-frame movie (`Event/T_EVENT_010_090.mp4`, movie_00, 26 frames).

Independent FFmpeg 9.1 PCM goldens (`ffmpeg -v error -y -i <mp4> -map 0:a:0 -f s16le -acodec pcm_s16le`):
* `logo_en/jp/sc.s16le` 7,784,000 B sha256 `4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc`
  (1,946,000 stereo frames each)
* `movie0.s16le` 208,000 B sha256 `6c723ebf7fe7876c11a4f5b6703c794f060a612ff1c6f816ec2f0ac79ae97a1c`
  (52,000 stereo frames)

### Decode parity (real OpenH264 v2.6.0 + real FDK-AAC v2.0.3)

* **AAC, all 85 originals:** 84 with audio + 1 correctly failing closed as
  no-audio; `access_units=16642`, `pcm_frames=16916800`, `failed=0`,
  `hash64=57d6d32059f9047e`, `non_lc=0` (`dg_video_ps4_tests`).
* **FDK-AAC vs FFmpeg PCM goldens:** logos bit-exact through the runtime feeder
  (`logoPcm sha256 ca3949c3314757d852d583cf57f9c8bd7276e61bba0c37920c0420dfcc2b7ecc`,
  1,946,000 frames, 7,602 grains, 7602 blocks / 1,946,112 hw frames, 0 mismatches);
  `movie0` PCM sha256 `6c723ebf…` exact in the audio-clock playback test and
  `dg_movie_audio_tests` (real PCM checks with FFmpeg goldens). The prepared
  uniform720 audio path matches the same prepared FNV anchors
  (`movie_00 65f1b509c0659983`, `movie_01 a2d00c698de50b83`,
  `movie_68 b0ce52ee0aa98ed8`). Prepared `headTrim=2048` (elst media_time 1024
  + AAC priming 1024) is correct, verified against the original logo
  (MAD 987 vs 11374 when shifted by 1024; a43 r2).
* **OpenH264, all 85 originals:** `real-movies: movies=85 failed_movies=0
  fps24=75 fps30=10 frames=8811 bytes=12180326400 hash64=0x68fbee0717048681`;
  `original-movies: movies=85 failed_movies=0 bframe_movies=1 frames_decoded=1665`
  (B-frame/composition-offset path verified). Real boot logo: 1920x1080 24 fps
  973 frames 40.5417 s, `frame0_rgba_sha256=32731f4b47885d3b4f95968d17193edda666ec8567b95fa53b07fed603ceb2df`,
  last frame `d7489c5f92e95426f405806b89a221d798c8dd31992b20de26caf7a97789fc99`.
* **A/V sync:** audio-mastered audio clock drives the logo clock: a26 E2E shows
  973/973 frames presented, 0 dropped, 2433/2433 audio-driven ticks, 0 stalls,
  0 fallbacks, max drift ~1.0e-12 s, live PCM bit-exact vs sha256 `ca3949c3…`.
  Localized logos resolve via catalog: `en→movie_68`, `ja→movie_69`,
  `zh-Hans→movie_70`; mid-frame surfaces pairwise distinct
  (`9df956f5…`, `cc0bcce3…`, `c0866ac2…`); late-callback jitter (every 5th tick
  after present) still 973/973, 0 dropped, drift 1/60 s.
* **Wall-clock boot-logo presenter test (`dg_ps4_boot_logo_present_tests`):**
  PASS 126 checks with `presents=2433 skips=0`; its `service_frames=962`,
  `service_dropped=11`, `last_frame=972` is the no-audio wall-clock feed (a33's
  suite feeds no audio), not audio-mastered playback; the audio-driven suites
  above show 973/973 with 0 drops. This is documented, not hidden.

### Orbis GNM=ON cross-build and ELF closure

Host: Windows (MinGW g++ 14.2.0) for tests. Orbis: OpenOrbis v0.5.4 toolchain,
LLVM/clang 20.1.8, CMake 3.31.6/Ninja, `DG_RENDER_PS4_GNM=ON`,
`DG_VIDEO_ENABLE_OPENH264=ON`, `DG_VIDEO_ENABLE_AAC=ON`. Evidence
`reports/evidence/fix05/owner/orbis/`:

* `render_ps4_gnm=ON`, `gnm_backend=opengnm`, 7 GNM shaders compiled/validated
  (`shader-manifest.json` sha256 `8cfd506e4228032e6230e67b6ec270e3d9ae130a50a5bf455af7a218e0bd3cd2`,
  staged at `/app0/assets/shaders`), `libopengnm` sha256 `fd82adff…`.
* Rebuilt after integrating a39 routing, a33 presentation, a12 r2 loop-wrap fix
  and b0a65d17/a599ba19 test commits (source stack at `70b21ad9`; rebuild log
  `work/fix05/orbis_runtime_build_a12.log`, RC=0):
  `drunken_goddess.elf` 10,182,712 B sha256
  `eb2b055f0f098d405ad53bf67ad3734f433f0c482584939f0e4dd250e3988fde`;
  `drunken_goddess.oelf` 10,433,256 B sha256
  `97dc2ba2b5da177a6fc4c2bd68e4a11bff15e4a2fd612a33581e6644501d0a9f`;
  `drunken_goddess.eboot.bin` 8,364,176 B sha256
  `42b18333cb3a3c5e50207d9b04f35a42e6198ebaedc738cf4fa45ff82e1a59ac`;
  fake PKG 10,944,512 B sha256 `baca4a5e8e2e6ec78171db7fd4be6d1d8fdafd22f9425fda9ebda0d784e54842`,
  `pkg_validate` 28/28 checks OK. (`build-info.txt` in
  `reports/evidence/fix05/owner/orbis/`.)
* DT_NEEDED: `libSceAudioOut.so`, `libSceGnmDriver.so`, `libScePad.so`,
  `libSceUserService.so`, `libSceVideoOut.so`, `libkernel.so`.
* a12 checker `check_elf_decode_closure.py --require-openh264 --require-gnm`
  exit 0 on this ELF: `openh264_compiled=compiled_true`,
  `openh264_create=non_stub_other`, `ffmpeg_compiled=stub_false`,
  `wels=True/True`, `openh264_ok=True`, `gnm_ok=True`.
* **GNM=ON matters** (a21 finding): with GNM=OFF clang constant-folds
  `prepareTitle` after the `kGnmCompiledIn` guard, dropping the audio/video/movie
  wiring; therefore the real closure evidence here is from a GNM=ON ELF.
* **Real symbols + direct call xrefs in this ELF** (owner `elf_closure_xrefs.txt`,
  llvm-nm/llvm-objdump):
  * Defined (107 key symbols, full list in `elf_closure_xrefs.txt`):
    `WelsCreateDecoder` (0x4e3cf0, 52 B),
    `WelsDestroyDecoder` (0x4e3d30, 18 B), `aacDecoder_Open` (0x5357f0),
    `aacDecoder_ConfigRaw` (0x534ea0), `aacDecoder_Fill` (0x535d90),
    `aacDecoder_DecodeFrame` (0x535e10), `aacDecoder_Close` (0x535d00),
    `aacDecoder_SetParam` (0x535110), `aacDecoder_GetStreamInfo` (0x537ae0),
    `AacDecoder` wrapper (0x4b7b80..), `Mp4MovieAudioPcmSource` (0x4c1a00..),
    `MovieAudioPlayback` (0x3dabe0..), `mixMovieAudio` (0x3db550), `VideoService`,
    `MoviePresentationService` (0xcb560..), `Ps4RuntimePorts::tickBootVideo`
    (0xe2cb0, 454 B), `Ps4RuntimePorts::Impl::audioRenderCallback` (0xdc7f0),
    `Ps4AudioRuntime::openWithCallback` (0x432020).
  * 19 direct call xrefs from dg wrapper code into the decode libraries
    (39 including intra-library calls):
    15 FDK calls (`AacDecoder::Impl::openHandle → aacDecoder_Close/Open/SetParam/ConfigRaw/GetStreamInfo`;
    `tryDecode`/`replayHistory → aacDecoder_Fill/DecodeFrame/GetStreamInfo`;
    `AacDecoder` dtor/close/open → `aacDecoder_Close`) and 4 OpenH264 calls
    (`OpenH264DecodeHook::resetDecoder → WelsCreateDecoder` at 0x4d34ea twice /
    `WelsDestroyDecoder`; `close → WelsDestroyDecoder` at 0x4d32d3).
  * Hook probe: `ps4OpenH264HookCompiled` @0x4d0640 bytes
    `55 48 89 e5 b0 01 5d c3` (returns true); `createPs4OpenH264DecodeHook`
    @0x4d0650 372 B real hook; `ps4FfmpegHookCompiled` @0x4d0620 bytes
    `55 48 89 e5 31 c0 5d c3` (returns false, intentional OFF stub) and
    `createPs4FfmpegDecodeHook` stores null.
  * Runtime wiring present in the same ELF (26 unique caller→callee call xrefs):
    `prepareTitle` loads `audioRenderCallback` (lea at 0xdf536) and calls
    `openWithCallback` (0x432020 from 0xdf54b); `audioRenderCallback` tail-jumps
    `mixMovieAudio` (0x3db550 at 0xdc867);
    `VideoService` ctor/dtor/stop/preload/play/seek/update call
    `MovieAudioPlayback` ctor/stop/prepare/start/seek/clearRepayment;
    `MovieAudioPlayback` calls `Mp4MovieAudioPcmSource` ctor/open/close and
    `Ps4RuntimePorts::tickBootVideo` is reached via a jump at 0x53e0 (to 0xe2cb0);
    `MoviePresentationService` (startMovie/on_presentation_event/tick/
    on_dialogue_event) is linked; the string `movie audio path enabled:
    Mp4Demuxer + AAC-LC -> MovieAudioGrainFeeder -> Ps4AudioOutClock` and
    `ps4-openh264-software-decode` are present.
* Orbis static libs: `libdg_openh264_orbis.a` 680,894 B sha256
  `b6b52ad12010a8a990d556f65f7deb0d43bc0079bab174b837043ed80328aba6`;
  `libdg_aac_orbis.a` 1,384,316 B sha256
  `20f965bc21d2f112f14832082a7f7b5316c133f6466d516460688bc393a712e1`
  (FDK-AAC v2.0.3 source archive sha256 `e25671cd96b10bad896aa42ab91a695a9e573395262baed4e4a2ff178d6a3a78`);
  `libopengnm` 440,932 B sha256 `fd82adff011490d6e279b05736dfbb92153c6a0fec82696b27ff31716f5f749f`;
  `psbc` 91,372,661 B.

### Performance observation (host, honest)

`dg_ps4_boot_logo_video_tests` decoded the 1080p 973-frame boot logo on this VM
in `elapsed_ms=53586` (~18.2 decode fps) for 40.54 s of 24 fps content; the
`dg_video_ps4_tests` real-movie sweep decoded 8811 frames across 85 originals in
`elapsed_ms=100239` (~87.9 fps aggregate). These are MinGW host numbers; PS4
console decode throughput / real-time margin is **PENDING** (needs hardware
measurement; no console here).

### Residual gaps / out-of-scope items (flagged truthfully)

* **Full-package build default:** on the a50 lineage `build-ps4-full-package.sh`
  defaults `PS4_RENDER_PS4_GNM=OFF` and does not stage GNM shaders; a21/a41 show
  that path produces a non-wired (non-bootable) ELF and the closure gate only
  checked decode symbols. a41's fail-closed GNM-on full-package slice was still
  in progress and is not on this branch; the Orbis ELF verified here is built
  explicitly with GNM=ON via `build-ps4-runtime.sh`. Release integrators must
  apply the GNM-ON full-package fix (tracked in #fix05) before shipping.
* **Boot-logo content parity (a30 review):** the shipped prepared720 bundle uses
  720p re-encoded logos rather than original 1080p copies; Notice phase ignores
  the confirmed 5.5 s timeline and the Fam standby clip; synchronous boot slice
  auto-confirms LanguageSelect. These are boot-sequence parity tasks outside
  fix05's decode-backend scope, handed off below.
* **Boot OP skip-ability (a35, in progress):** live boot slice has no input poll
  seam for the original skip button; not on this branch.
* **Fam movie routing (a58):** 54/85 Fam movies are emitted as `PlayFamAnim`
  routed to category animation; `FamRuntimeHost` is host-only in ps4_app.
* **FFmpeg decode hook:** intentionally remains OFF stub (not part of the PS4
  backend; OpenH264 is the real backend).

## Changes

Commit stack on `agent-44/fix05` (oldest → newest):

| Commit | Source | Content |
|---|---|---|
| `58eb89f8` | owner base | owner AAC wrapper rewrite + adapter |
| `9bf32356` | a50 | FDK-AAC v2.0.3 production Orbis closure in `scripts/ps4/ci/{build-ps4-runtime,build-ps4-full-package}.sh`, `.github/workflows/build-ps4.yml`, docs/validator/reproduce export, evidence |
| `b275d472` | a33 | boot-logo presentation fix: `src/ps4_app/boot_logo_video_backend.{h,cpp}`, `ps4_entry.cpp`, `ps4_runtime_ports.{h,cpp}`, `runtime_engine.{h,cpp}`; `test_boot_logo_presentation_review.cpp` (126 checks) |
| `fbdaa15a` | a43 | movie audio path: `src/video/mp4_movie_audio_source.{h,cpp}` (path-based `Mp4MovieAudioPcmSource`), `src/runtime/movie_audio_playback.{h,cpp}`, `src/runtime/video_service.{h,cpp}`, `src/ps4_app/ps4_runtime_ports.cpp` (`openWithCallback` audio render callback), tests `mp4_movie_audio_source_tests` / `movie_audio_playback_tests` / `movie_audio_runtime_tests` |
| `50a60f91` | a2 | integration + real PS4 Orbis closure evidence + `src/video/ps4_openh264_hook.cpp` B-frame/ctts fix, `src/video/aac_decoder.{h,cpp}`, `src/video/mp4_demuxer.*`; report/evidence |
| `4cb15484` | a39 | recovered movie/wait routing: `src/ps4_app/movie_presentation_service.{h,cpp}`, `src/ps4_app/runtime_engine.{h,cpp}`, `src/event_runtime/.../event_router.{hpp,cpp}` (capability filter), `tests/ps4_app/test_movie_command_routing.cpp` |
| `32014aae` | a26 | `tests/ps4_app/test_boot_logo_av_integration.cpp` end-to-end A/V boot logo + movie0/no-audio tests |
| `15a1bcbf` | owner | routing test also resolves the extracted original root (`PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Movie/...`) |
| `b0a65d17` | a26 r2 | localized EN/JP/SC boot logos + late-callback jitter test updates (772 checks) |
| `a599ba19` | a48 | `tests/ps4_app/fix05_av_parity_tests.cpp` + `tools/video/fix05_agent48_av_parity.py` end-to-end A/V parity harness vs FFmpeg PCM/RGBA goldens; owner conflict resolution in `tests/ps4_app/CMakeLists.txt` keeps a39 + a26 + a48 test targets |
| `634004f0` | a12 r2 | loop-wrap A/V defect fix: `src/runtime/video_service.cpp` restarts looped audio at clip-local position + clears underrun debt; `src/video/ps4_audio_clock.{h,cpp}` `clearDebt()`; `tools/ps4/fix05/agent12/loop_wrap_debt_regression_test.cpp` |
| `70b21ad9` | owner | repair CMake `source-dir` paths in a26/a39/a48 test targets after cherry-pick conflict resolution |

Owner evidence added under `reports/evidence/fix05/owner/` (text/log/JSON only,
no media/binaries): host suite logs and summary, Orbis `build-info.txt`,
closure files, `elf_decode_closure_agent12.json`, `elf_closure_xrefs.txt`,
`SHA256SUMS.txt`, shader manifest/logs, ELF headers/imports.

## Verification

All commands run on this RDP (`C:\dgps4-a44`), MinGW g++ 14.2.0, CMake 3.31.6,
Ninja; host configure with `-DDG_BUILD_TESTS=ON -DDG_VIDEO_ENABLE_FFMPEG=OFF
-DDG_VIDEO_ENABLE_OPENH264=ON -DDG_VIDEO_ENABLE_AAC=ON` against OpenH264 v2.6.0
host `libdg_openh264.a` and FDK-AAC v2.0.3 host `libdg_aac.a` (sha256 `0e28f4d5…`).
Test env: `DG_VIDEO_ORIGINAL_DIR=work/fix05/orig_videos`,
`DG_VIDEO_MOVIE_DIR=work/canon_uroot/uroot/movies` (prepared uniform720, 85 files
118,386,369 B), `DG_MOVIE_AUDIO_PCM_DIR=work/fix05/ffmpeg_pcm`,
`DG_FIX05_LOGO_MP4=.../Logo/T_PRERENDER_OP_EN.mp4`, `DG_VIDEO_ENABLE_OPENH264=ON`.

| Suite | Result (rc=0) |
|---|---|
| `dg_video_tests` | PASS 1117 checks |
| `dg_movie_audio_tests` | PASS 2755 checks, 0 failures; real PCM logo/movie0 hashes match FFmpeg; avsync 2433 audio ticks |
| `dg_movie_audio_source_tests` | checks=72804 failures=0; 85 originals (84 audio/1 no-audio), 16,916,800 frames, 16,642 AUs, 333 seeks, logoPcm sha `ca3949c3…`; prepared 85/84 audio/336 seeks |
| `dg_movie_audio_runtime_tests` | PASS 35 checks; blocks=7602 frames=1,946,112 pcm_frames=1,946,000 mismatches=0 |
| `dg_movie_audio_playback_tests` | checks=9780 failures=0; prepared FNV `65f1b509c0659983`/`a2d00c698de50b83`/`b0ce52ee0aa98ed8`; original logo 1,946,000f sha `ca3949c3…` |
| `dg_runtime_tests` | checks=6694 failures=0 ALL TESTS PASSED |
| `dg_ps4_video_presentation_tests` | 683 checks, 0 failures |
| `dg_ps4_boot_logo_video_tests` | PASS 168 checks; real logo `ps4-openh264-software-decode` 1920x1080 24fps 973f, frame0 `32731f4b…`, elapsed 53.6 s (host) |
| `dg_ps4_boot_logo_present_tests` | PASS 126 checks; presents=2433 skips=0, service_frames=962 dropped=11 (wall-clock, no audio), mid 2304/2304 nonblack, final 0/2304 |
| `dg_ps4_movie_command_routing_tests` | PASS 799 checks (rerun post-a12) with real originals: script `CS_Battle_FamRule_CutIn`/`T_FAM_RULE_CUTIN` 42f presented+stop, `CS_EVENT_END05_00`/`T_PRERENDER_TOILET_STAIRS_DEATH` 270f wait_resumes=1 finished=2, `CS_Search_FamRoomDocuments`/`T_SPECIALART_000` 144f routed_delta=6; passes from both extracted root and `.../Content/Bacchus/Movie` |
| `dg_video_ps4_tests` | PASS 24002 checks; AAC 85/84/1 failed=0 AUs=16642 frames=16916800 hash64 `57d6d32059f9047e`; real-movies 85 failed=0 8811f hash64 `0x68fbee0717048681`; original-movies 85 failed=0 bframe=1 1665f |
| `dg_ps4_runtime_engine_tests` | PASS |
| `dg_ps4_entry_real_flow_tests` | PASS |
| `dg_ps4_app_tests` | all checks passed |
| `dg_event_runtime_tests` | 91 tests run, 0 failed |
| `dg_boot_logo_av_integration_tests` (a26 r2) | PASS checks=772 (owner rerun on `a599ba19`, before a12 r2 integration; rebuilt RC=0 after a12): EN/JP/SC/EN-jitter logos 973/973 presented 0 dropped, 2433/2433 audio-driven ticks, live PCM sha `ca3949c3…`, drift 1.01608e-12 (jitter 1/60 s), mid surfaces distinct; movie0 26/26 + seek(0.5)/replay 28000f sha `6c723ebf…`; no-audio movie_51 42/42 wall |
| `dg_fix05_av_parity_tests` + `tools/video/fix05_agent48_av_parity.py` | PASS (owner rerun on `a599ba19` before a12 r2 integration; rebuilt RC=0 after a12; JSON `reports/evidence/fix05/owner/logs/av_parity_owner.json`, orchestrator log in `reports/evidence/fix05/owner/logs/`): test checks=844 failures=0, orchestrator 231/231 checks; 3 logos + movie0 + cutin + RuntimeEngine boot slice 973/0; PCM max diff 3.9995 LSB (SNR 87.09 dB) logos, movie0 bit-exact; frame PSNR 47.16–60.36 dB, 9 anchors exact |
| `tools/ps4/fix05/agent12/loop_wrap_debt_regression_test.cpp` (g++ -std=c++17 against post-a12 `ps4_audio_clock.cpp` + `movie_audio_output.cpp`) | PASS: OLD start(0)+debt err_frames min=-512 max=1872; NEW start(local)+clearDebt err_frames 0..0 on 150 lap-2 grains, debt 0, timeline monotonic; log `reports/evidence/fix05/owner/logs/loop_wrap_debt_regression_owner.log` |

Orbis cross-build command (Git Bash):
`OO_PS4_TOOLCHAIN=.../work/openorbis/OpenOrbis/PS4Toolchain PS4_OUT_DIR=.../work/fix05/out-runtime
PS4_BUILD_ROOT=.../work/fix05/build-runtime PS4_RENDER_PS4_GNM=ON PS4_JOBS=4
OPENH264_SRC=... OPENH264_ORBIS_LIBRARY=... AAC_SRC=... AAC_ORBIS_LIBRARY=...
GLSLANG_ROOT=... PS4_PSBC_WORK=... PS4_PSBC_DIST=... bash repo/scripts/ps4/ci/build-ps4-runtime.sh`
→ RC=0; ELF/OELF/eboot/PKG hashes in `reports/evidence/fix05/owner/orbis/build-info.txt`;
`python agent12_check_elf_decode_closure.py --require-openh264 --require-gnm
--json-out ... out-runtime/drunken_goddess.elf` → exit 0 (`openh264_ok=True
gnm_ok=True`), see `orbis/elf_decode_closure_agent12.json`.

## Handoff / Next steps

1. **Console verification (PENDING, needs PS4 hardware):** boot the GNM=ON PKG on
   a real PS4 via p95/PS4 CI; confirm GNM present/scanout, `libSceAudioOut`
   `openWithCallback` cadence on console, real boot logo playback with audio,
   packaged movie playback with the real media staged under `/app0/movies`, and
   measure 1080p OpenH264 + FDK-AAC decode throughput against 24/30 fps content
   (host VM measured ~18 fps single-thread for the 973-frame logo, so real-time
   margin on console must be measured and, if needed, decode buffering tuned).
2. **Apply a41's fail-closed GNM-ON full-package fix** to the release branch:
   `build-ps4-full-package.sh` must default/require `PS4_RENDER_PS4_GNM=ON`,
   source `gnm_prepare.sh`, stage the 7 `.sb` shaders, and gate the ELF on GNM +
   wiring markers (a21 finding: GNM=OFF folds away `prepareTitle` wiring).
3. **Boot-sequence parity follow-ups:** a19 Notice clip/5.5 s timeline, a30
   original-1080p logo payload/action manifest alignment, a35 live OP
   skip-button input seam, a37 independent review findings.
4. **Fam movie wiring:** a58's finding that `PlayFamAnim` movies (54/85) are
   host-only (`FamRuntimeHost`) in ps4_app needs a PS4 runtime host binding if
   Fam cut-ins are expected during story playback.
5. Re-run the two host suites and a12 closure check after any merge from other
   squads; evidence paths in `reports/evidence/fix05/owner/`.
