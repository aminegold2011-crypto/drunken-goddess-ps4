# fix05 helper agent-2 — final integration + real PS4 Orbis build closure (GNM + OpenH264 + FDK-AAC)

## Summary

Independent final-integration and build-closure slice for fix05. I assembled a
single candidate branch `agent-2/help-fix05` on top of owner `agent-44/fix05`
@ `58eb89f8` with the three verified helper slices still missing from the owner
tip:

- `9bf32356` (a50): production FDK-AAC v2.0.3 Orbis closure in the PS4 build
  scripts, workflow, validator, reproduce scripts and docs;
- `b275d472` (cherry-pick of a33 `d78ed761`): boot-logo presentation fix
  (`shared_video_tick -> tickBootVideo`);
- `fbdaa15a` (cherry-pick of a43 `a676018f`, conflict-resolved): production
  movie audio path (`Mp4MovieAudioPcmSource`, `MovieAudioPlayback` /
  `mixMovieAudio`, `VideoService` `movieAudioEnabled` lifecycle, PS4
  `Ps4AudioRuntime::openWithCallback` render callback).

I then built the full host suite from this merged tree with the real pinned
OpenH264 v2.6.0 + FDK-AAC v2.0.3 (no FFmpeg host path), ran every decode/audio
suite against the 85 extracted original movies and the prepared uniform720 pack,
and **cross-built `drunken_goddess` for PS4 with `DG_RENDER_PS4_GNM=ON`,
`DG_VIDEO_ENABLE_OPENH264=ON` and `DG_VIDEO_ENABLE_AAC=ON`** (OpenOrbis v0.5.4,
LLVM 20.1.8, OpenGNM, 7 PS4 shaders). The resulting ELF, OELF, eboot and fake
PKG build and validate 28/28, and the ELF now carries the real decode backends:
`WelsCreateDecoder` is called from `OpenH264DecodeHook::resetDecoder` and all
five `aacDecoder_*` entry points are called from `AacDecoder`; the
`ps4FfmpegHookCompiled` / `createPs4FfmpegDecodeHook` path remains the intended
OFF stub. Console/hardware execution (real PS4 boot, GNM present, AudioOut,
ElectraPlayer comparison) is **PENDING/BLOCKED — no PS4 hardware was
available**.

## Findings

1. **The merged stack builds and passes host verification as one unit.**
   With the owner's `58eb89f8` AAC wrapper rewrite + a43's path-based
   `src/video/mp4_movie_audio_source.{h,cpp}` + a50's AAC build closure + a33's
   presentation tick, all 10 targeted host suites pass with real OpenH264
   2.6.0 and FDK-AAC 2.0.3 libraries (see Verification table). Decoded audio
   matches independently FFmpeg-decoded PCM goldens: logos `4a828b2f…` (in the
   a10 grain pipeline) and `ca3949c3…` (a43/MovieAudioPlayback FDK output with
   pad/tail-zero handling), movie0 `6c723ebf…`.
2. **The PS4 ELF closure is real, not just defined static-lib symbols.**
   `drunken_goddess.elf` (10,142,496 B, sha256 `91a2b605…`) defines
   `WelsCreateDecoder` (0x4e05b0) / `WelsDestroyDecoder` (0x4e05f0),
   `aacDecoder_Open` (0x5320b0) / `ConfigRaw` (0x531760) / `Fill` (0x532650) /
   `DecodeFrame` (0x5326d0) / `Close` (0x5325c0) / `SetParam` (0x5319d0),
   `dg::video::AacDecoder` methods and `dg::runtime::MovieAudioPlayback` /
   `mixMovieAudio`. `objdump -d` shows 18 direct call xrefs into these decode
   libraries from the wrapper code: `AacDecoder::Impl::openHandle` calls
   `aacDecoder_Open` (`0x4b5bd9`), `aacDecoder_SetParam` (`0x4b5bf4`),
   `aacDecoder_ConfigRaw` (`0x4b5cdd`), `aacDecoder_Close`; `tryDecode` calls
   `aacDecoder_Fill` (`0x4b5ecb`) + `aacDecoder_DecodeFrame` (`0x4b5f8c`);
   `replayHistory` calls `Fill` (`0x4b6511`) + `DecodeFrame` (`0x4b6521`).
   `createPs4OpenH264DecodeHook` (0x4ccf10, 372 B) allocates and constructs the
   `OpenH264DecodeHook` vtable object; `OpenH264DecodeHook::resetDecoder`
   calls `WelsDestroyDecoder` then `WelsCreateDecoder` (`0x4cfdaa`);
   `ps4OpenH264HookCompiled()` returns 1 (`b0 01`). a12's independent checker
   reports `openh264_compiled=compiled_true`, `openh264_create=non_stub_other`,
   `openh264_ok=True`, `gnm_ok=True`, `wels=True/True`.
3. **GNM closure holds in the same ELF.** `render_ps4_gnm=ON`,
   `gnm_backend=opengnm`; `libopengnm.a` 440,932 B sha256 `fd82adff…` (OpenGNM
   `4b295ca5…`, 27 sources); 7 `.sb` shaders compiled with `opengnm-psbc.exe`
   and validated for target=ps4 base (`shader-validate.log`), copied to
   `/app0/assets/shaders`; DT_NEEDED = libkernel.so, libScePad.so,
   libSceAudioOut.so, libSceUserService.so, libSceGnmDriver.so,
   libSceVideoOut.so; marker `ps4-openh264-software-decode` present.
4. **PS4-only translation units now compile in a real PS4 link.** The Orbis
   build log shows `mp4_movie_audio_source.cpp`, `aac_decoder.cpp`,
   `mp4_demuxer.cpp`, `ps4_openh264_hook.cpp`, `movie_audio_playback.cpp`,
   `video_service.cpp`, `boot_logo_video_backend.cpp` and
   `ps4_runtime_ports.cpp` (`[242/248]`) compiled for
   x86_64-pc-freebsd12-elf and linked into `drunken_goddess` (`[248/248]`).
   This exercises a33's `tickBootVideo` and a43's `openWithCallback` wiring,
   which host builds do not compile.
5. **a43 conflict resolution was required and is documented.** Owner `58eb89f8`
   and a43 `a676018f` both add an `Mp4MovieAudioPcmSource` with incompatible
   APIs. I kept a43's path-based `src/video/mp4_movie_audio_source.{h,cpp}` and
   its `tests/video/mp4_movie_audio_source_tests.cpp`, removed the owner's
   duplicate `tests/video/movie_audio_source_tests.cpp`, and pointed root
   `CMakeLists.txt` `dg_movie_audio_source_tests` at the a43 test. Result:
   `dg_movie_audio_source_tests` 72,804 checks 0 failures, and
   `dg_movie_audio_playback_tests` 9,780 checks 0 failures. (a55 `4272de7d`
   is an alternative integration that adapts a43 to the owner's demux-borrowing
   adapter instead; the owner must pick one API, not merge both.)
6. **Not integrated: a42 `75ef9698`.** a47's round-3 note recommends keeping
   the owner's AAC wrapper rewrite (`58eb89f8`), which a43 compiles unchanged.
   a42's flush/D1-D4/M1 parity is therefore not independently verified by me;
   it remains for the AAC wrapper owner.
7. **Observed limits, stated honestly.**
   - `dg_ps4_boot_logo_present_tests` passes (126 checks) with 2,433 presents,
     0 movie_skips, mid frame 2304/2304 non-black and final frame black; it
     reports `service_frames=962 service_dropped=11 service_last_frame=972`
     (wall-driven clock) and `audio_updates=31`. The A/V-driven clock parity
     (a33 F2 / a48 slice) is not claimed here; this suite validates
     presentation, not audio-mastered frame delivery.
   - `DG_VIDEO_ENABLE_FFMPEG=OFF` in both host and PS4 builds by design: the
     FFmpeg hook is an explicit OFF stub; OpenH264 + FDK-AAC are the production
     decode backends.
   - app0 in this Orbis build is the GNM shader fixture (7 `.sb` files); no
     movie media is bundled into the repo or fixture PKG. Real console playback
     of packaged movies was not run.
   - No PS4 console available: GNM present under real `libSceGnmDriver`, video
     decode performance on PS4 CPU, and `libSceAudioOut` output through
     `openWithCallback` are all console-PENDING.

## Changes

Branch `agent-2/help-fix05` (base `origin/agent-44/fix05` @ `58eb89f8`):

| commit | source | content |
|---|---|---|
| `9bf32356` | merge of a50 `agent-50/help-fix05` | PS4 build scripts/workflow/validator/reproduce FDK-AAC closure + docs + evidence |
| `b275d472` | cherry-pick of a33 `d78ed761` | boot-logo presentation tick (`ps4_runtime_ports`, `runtime_engine`, `boot_logo_video_backend`, `ps4_entry`) + 126-check regression test |
| `fbdaa15a` | cherry-pick of a43 `a676018f` (resolved) | `src/video/mp4_movie_audio_source.{h,cpp}` (a43 path-based), `src/runtime/movie_audio_playback.{h,cpp}`, `VideoService` movie-audio lifecycle, `ps4_runtime_ports.cpp` openWithCallback render, tests |
| report commit | agent-2 | `reports/helpers/fix05-agent-2.md` + `reports/evidence/fix05/agent2/` |

Evidence added under `reports/evidence/fix05/agent2/` (text only; no binaries
or media):

- `build-info.txt`, `SHA256SUMS.txt`, `video-closure.txt`, `aac-closure.txt`,
  `openh264-orbis-build-info.txt`, `aac-orbis-build-info.txt`,
  `opengnm-ps4-build-info.txt`, `shader-validate.log`, `shader-manifest.json`
- `elf_closure.json` / `elf_closure_check.txt` (a12 checker run on this ELF),
  `elf_decode_xrefs.txt` (symbol table, 18 call xrefs, hook disassembly)
- `host_tests_summary.txt`, `host_tests_details.txt`
- `prepared_720_manifest.json` (metadata for the 85-movie uniform720 pack)
- `reproduce_commands.md` (exact commands, env vars, tool versions, hashes)

## Verification

All commands and env are in `reports/evidence/fix05/agent2/reproduce_commands.md`.
Tools: MinGW g++ 14.2.0, CMake 3.31.6, Ninja 1.13.2, Python 3.12.10, LLVM
clang/clang++ 20.1.8, OpenOrbis v0.5.4, glslang 16.7.0, FFmpeg 9.1.

### Host (MinGW g++, DG_VIDEO_ENABLE_OPENH264=ON, DG_VIDEO_ENABLE_AAC=ON, FFMPEG=OFF)

Real libs: `libdg_openh264.a` 586,634 B sha256 `a3fe5980…`; `libdg_aac.a`
1,241,074 B sha256 `0e28f4d5…`. Env: `DG_VIDEO_ORIGINAL_DIR=<85 originals>`,
`DG_VIDEO_MOVIE_DIR=<prepared_720/movies>`, `DG_MOVIE_AUDIO_PCM_DIR=<ffmpeg_pcm goldens>`.

| suite | rc | observed |
|---|---|---|
| dg_video_tests | 0 | PASS: 1117 checks |
| dg_movie_audio_tests | 0 | PASS 2755 checks, 0 failures (goldens `4a828b2f…` / `6c723ebf…`) |
| dg_movie_audio_source_tests | 0 | checks=72804 failures=0; originals movies=85 (84 audio, 1 no-audio), totalFrames=16916800, totalAUs=16642, seeks=333, logoPcmSha256=`ca3949c3…`; prepared files=85 checked=84 seeks=336 |
| dg_movie_audio_runtime_tests | 0 | PASS 35 checks, 0 failures; blocks=7602, frames=1946112, pcm_frames=1946000, clock_s=40.544000, pcm_mismatches=0 |
| dg_movie_audio_playback_tests | 0 | checks=9780 failures=0; prepared FNV `65f1b509…`/`a2d00c69…`/`b0ce52ee…` (movie_00/01/68); originals logo frames=1946000 grains=7602 sha256=`ca3949c3…` |
| dg_runtime_tests | 0 | checks=6694; ALL TESTS PASSED |
| dg_ps4_video_presentation_tests | 0 | 683 checks, 0 failures |
| dg_ps4_boot_logo_video_tests | 0 | PASS checks=168; real logo backend=`ps4-openh264-software-decode`, 1920x1080 24fps 973 frames, presented=973 uploads=973 ends=1, frame0_rgba `32731f4b…`, last `d7489c5f…` |
| dg_ps4_boot_logo_present_tests | 0 | PASS checks=126; presents=2433 skips=0, service_frames=962 dropped=11, mid 2304/2304 nonblack, final 0/2304 |
| dg_video_ps4_tests | 0 | PASS 24002 checks; aac-original-movies movies=85 failed=0 AUs=16642 frames=16916800 hash64=`57d6d32059f9047e`; real-movies movies=85 failed=0 frames=8811; original-movies movies=85 failed=0 bframe_movies=1 |

### PS4 Orbis build (`bash scripts/ps4/ci/build-ps4-runtime.sh`)

Exit 0, `runtime ELF/OELF/eboot + fake PKG complete (28 pkg_validate checks OK)`:

- ELF 10,142,496 B sha256 `91a2b60599faafade289b5dde63567eb12b27d7fd584768424f6c9d92be01163`
- OELF 10,391,728 B sha256 `7a78ef4808fdfbef579234960d0fb6190121722e2094fc29a82bbb638361f183`
- eboot 8,330,032 B sha256 `072eed7f275b338be7078e6693ebb4ad9b29971068fbaa3fd876d422f2bdadb5`
- PKG 10,944,512 B sha256 `54e3606d47dcbf5e8a00f5cbd3370f5bad87899d259f905013eca2beb57a2ccf`
- Orbis libs: OpenH264 680,894 B sha256 `b6b52ad1…`; FDK-AAC 1,384,316 B
  sha256 `20f965bc…` (both match a50's expected hashes)
- 7 shaders validated (`validate_sb: 7 shader binary(ies) valid for PS4
  target=base`), manifest sha256 `8cfd506e…`

### Closure checker

`check_elf_decode_closure.py <ELF> --require-openh264 --require-gnm` (a12's
tool, sha256 `17bbd947…`): rc=0; `openh264_compiled=compiled_true
openh264_create=non_stub_other ffmpeg_compiled=stub_false wels=True/True
openh264_ok=True gnm_ok=True`; strings include `ps4-openh264-software-decode=1`,
`OpenH264 v2.6.0 software decode hook=1`, `/app0/assets/shaders=1`,
`ps4 gnm device=44`; needed libs as listed above.

## Handoff / Next steps

- **Owner a44 (integration):** either merge this branch or cherry-pick
  `9bf32356` + `d78ed761` (a33) + the a43 audio path, choosing ONE
  `Mp4MovieAudioPcmSource` API. If you prefer the owner demux-borrowing adapter,
  take a55 `4272de7d` for the audio path and still take `9bf32356` + a33
  `d78ed761`; if you take a43 as here, use the conflict resolution described in
  Findings 5 (do not merge both adapters/tests). `a43` in this branch is
  independent of a42; decide AAC wrapper D1-D4/M1 separately.
- **Release/integration gate:** this branch proves the GNM+OpenH264+FDK-AAC
  Orbis ELF closure with the merged movie-audio + presentation code. Re-run
  `build-ps4-full-package.sh` (fixture/full) on the final owner tip before
  claiming package closure; a50's gates require `AAC_SRC`, `OPENH264_SRC` and
  the ELF symbols now present here.
- **Console-PENDING (no hardware available):** actual PS4 launch of this ELF,
  GNM present path on `libSceGnmDriver`, movie presentation through
  VideoOut/VideoOut2, audio output via `Ps4AudioRuntime::openWithCallback`
  (`libSceAudioOut`), decode frame-rate/underrun measurements, and the earlier
  user-reported PKG crash (separate crash-fix track) must be verified on a real
  PS4 before the final release is claimed.
- **Residual host observation:** boot logo presentation suite dropped 11 of
  973 service frames under the wall-driven clock (`audio_updates=31`); a48's
  audio-mastered playback parity slice should be reconciled into the final
  owner tip and re-checked (not a failure of this slice).
