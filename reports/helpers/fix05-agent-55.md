# fix05 — agent-55 helper report: merged integration of owner 58eb89f8 + a33 boot-logo presentation + a43 movie-audio playback (adapted to owner source API), fail-closed fixes, exhaustive host verification

## Summary

Independent helper work on fix05 (owner agent-44). On branch
`agent-55/help-fix05` I merged the owner tip `agent-44/fix05` @ `58eb89f8`
with the two pending helper branches that were missing from it:

- **agent-33** `d78ed761` — boot-logo presentation fix
  (`shared_video_tick` -> `Ps4RuntimePorts::tickBootVideo`,
  `VideoServiceBootLogoBackend` tick hook, 126-check regression test).
  Cherry-picked cleanly as `d364a7cd`.
- **agent-43** `a676018f` — production `MovieAudioPlayback` +
  `VideoService` movie-audio wiring + `ps4_runtime_ports` AudioOut callback
  (`openWithCallback` + mixer), adapted by me to the owner's
  `Mp4MovieAudioPcmSource::open(const Mp4Demuxer&)` API (see Changes).

I also integrated agent-34's independent fail-closed finding (failed
`seekTo()` decoder reopen left stale buffered PCM/state), added diagnostics
and `lastError()` consistency in the owner adapter, and restored agent-43's
exhaustive 85-original/seek/prepared test suite as a separate target adapted
to the owner API: **16,476 checks, 0 failures** (16,308 from agent-43's suite
+ 168 `lastError()` consistency checks for invalid seeks across the 84
audio-bearing originals).

All builds/tests below are **host** (MinGW-w64 g++ 15.2.0) with real pinned
OpenH264 v2.6.0 and FDK-AAC v2.0.3 built from source and fed the 85 extracted
original MP4s + the prepared uniform720 pack. **PS4/Orbis ELF build, PS4-only
TUs (`src/ps4_app/ps4_runtime_ports.cpp` under `DG_TARGET_PS4`), real
AudioOut callback playback and console/HW behaviour remain PENDING** — not
verified here and not claimed.

## Findings

1. Owner tip `58eb89f8` alone is **not integrated**: it has no boot-logo
   presentation tick (`shared_video_tick`/`tickBootVideo` absent), no
   `MovieAudioPlayback` caller in `VideoService`/`ps4_runtime_ports` (movies
   decode audio into nothing), and no AAC build closure (agent-50 closed the
   build closure separately on `agent-50/help-fix05` @ `9bf32356`).
2. agent-43's `a676018f` does not compile as-is against owner `58eb89f8`:
   a43 expects a path-based source (`open(path)` + `info()`); owner's adapter
   borrows a caller-opened `Mp4Demuxer&` (`open(demux)` +
   `totalPresentationFrames()`). I adapted a43's `MovieAudioPlayback` to own
   the `Mp4Demuxer` (declared before, and destroyed after, the source).
3. Real fail-closed/diagnostic defects in `Mp4MovieAudioPcmSource`:
   - failed `open()` / invalid or unopened `seekTo()` did not populate
     `lastError()` (reported independently by agent-34 `481981cc`, same fix).
   - a failed `seekTo()` decoder reopen set `failed_` but left the pre-seek
     PCM queue/`queuePos_` intact and `finished_` false, so buffered stale
     frames could still be returned. Fixed to fail closed (`failed_=true`,
     `finished_=true`, `queue_/queuePos_` cleared) matching agent-34.
4. Reviewed a33's presentation fix and a43's `ps4_runtime_ports.cpp` /
   `VideoService` wiring: `AudioCallbackState` publishes the
   `MovieAudioPlayback*` only after service creation and clears+stops before
   teardown; mixer renders first, then `mixMovieAudio`; boot-logo tick
   presents through `Ps4VideoPresentation::tick` with an empty overlay (no
   re-entry into `engine.tick()` during synchronous `RuntimeEngine::start()`).
   No defect found in either reviewed slice.
5. Original-game audio parity reproduced: 85 originals = 84 with AAC audio +
   1 no-audio (`T_FAM_RULE_CUTIN`, fails closed with `lastError()` populated).
   All 84 decode byte-exact vs an independent direct-decoder reference:
   16,916,800 presented frames, 16,642 access units, 333 bit-exact seek-slice
   comparisons, `tailZeroFrames=0`, `decodeErrors=0`. Logos EN/JP/SC decode
   identically: FDK sha256
   `ca3949c3314757d852d583cf57f9c8bd7276e61bba0c37920c0420dfcc2b7ecc`
   (`hash64=0xe744a402548cecd6`); movie0 (`T_EVENT_010_090`) FDK PCM is
   bit-identical to FFmpeg 9.0.2 reference (`6c723ebf…`); logo FDK vs FFmpeg:
   `max_abs_diff=4`, `exact=68.14%`, `snr_db=87.09`.
6. Prepared uniform720 pack (`movie_00/01/68`, editMediaTime=1024, headTrim
   2048): `movie_00` 52,000 frames FNV `65f1b509c0659983` tail 800;
   `movie_01` 112,000 frames FNV `a2d00c698de50b83` tail 384; `movie_68`
   1,946,000 frames FNV `b0ce52ee0aa98ed8` tail 400, PCM sha256
   `fc891522032e428b2ee8ee31fc8d114fe34ee27e375e842ee7cc820e09cfc4f4`.
7. Real boot logo through the merged stack: OpenH264 decodes 973 frames
   (1920x1080, 24 fps, 40.5417 s); unified presenter presents 2,433 frames
   (0 skips), mid-frame 2,304/2,304 non-black, final frame 0/2,304
   non-black; `RuntimeEngine::start()` boot ticks present the logo.
8. No stubs/placeholders accepted: decoder backends are real OpenH264 and
   FDK-AAC builds; regions not exercised on host (Orbis build, console
   AudioOut callback) are explicitly PENDING.

## Changes

Files on `agent-55/help-fix05` (relative to `58eb89f8`):

- `src/video/mp4_movie_audio_source.{h,cpp}` (owner adapter, minimal reviewer
  additions):
  - diagnostic accessors `editMediaTime()`, `framesDelivered()`,
    `timelinePositionFrames()`, `tailZeroFrames()`, `accessUnitsDecoded()`,
    `decodeErrors()`, `seeks()` (wrapping existing `stats_`, counters
    maintained in open/seek/decode/read; `timelinePositionFrames_` resets per
    seek epoch, delivered/tail counters cumulative since open).
  - `open()` failures and `seekTo()` failures now set `error_` so
    `lastError()` matches the returned error; failed seek reopen now fails
    closed (clears stale queue, `finished_=true`).
- `src/runtime/movie_audio_playback.{h,cpp}` (from a43, adapted): owns
  `Mp4Demuxer demux_` before `source_`; `prepare()` opens demux then
  `source_.open(demux_)`; `stop()`/failure paths close source then demux;
  uses `totalPresentationFrames()`, `editMediaTime()`, `headTrimFrames()`.
- `src/runtime/video_service.{h,cpp}`, `src/ps4_app/ps4_runtime_ports.cpp`
  (from a43): movie audio feeder/source lifecycle in `VideoService`
  (`setClock` in ctor, `stop` in dtor/teardown, fail-closed `preload`, start
  from Ready/Ended, seek reposition + `clearRepayment`, loop restart, report
  fields) and AudioOut callback mixer (`openWithCallback` +
  `mixMovieAudio`), audio callback publishes/clears playback safely.
- `src/ps4_app/boot_logo_video_backend.{h,cpp}`,
  `src/ps4_app/ps4_runtime_ports.{h,cpp}`, `src/ps4_app/runtime_engine.{h,cpp}`,
  `src/ps4_app/ps4_entry.cpp`, `src/runtime/ps4_video_presentation.*`
  (from a33): `tickBootVideo` + `shared_video_tick` presentation hook.
- `tests/video/mp4_movie_audio_source_tests.cpp` (new target
  `dg_mp4_movie_audio_source_tests`, a43's exhaustive suite adapted to owner
  `open(demux)` API via `openSource()`, + 2 invalid-seek `lastError()`
  consistency checks per audio movie).
- `tests/runtime/movie_audio_playback_tests.cpp` (from a43, adapted to owner
  accessors; 9,780 checks with prepared pack).
- Root `CMakeLists.txt` (conflict resolved: single
  `dg_movie_audio_source_tests` + new `dg_movie_audio_playback_tests`),
  `tests/video/CMakeLists.txt` (kept owner target
  `movie_audio_source_tests.cpp`, added `dg_mp4_movie_audio_source_tests`),
  `src/runtime/CMakeLists.txt`, `tests/runtime/CMakeLists.txt`.
- `reports/evidence/fix05/agent55/` (`verification_summary.json`,
  `integration_notes.md`, 11 test logs + build tail + video_ps4 tail).
- Cherry-picked provenance kept: a33 report/evidence and a43 report/evidence
  are present in the tree from those commits.

Build/test environment (host, not committed): `C:\mingw64\bin\g++.exe`
15.2.0, CMake 4.5.0, Ninja 1.13.2; host OpenH264 v2.6.0 commit
`652bdb77…` archive sha256 `7a060916…60a85` -> `libdg_openh264.a`
621,582 B sha256 `9b17b3ae6e5261bf31bf5b47edc5b9fa318fa529c9ded7d464841f948a6976b4`;
FDK-AAC v2.0.3 archive sha256 `e25671cd…3a78` -> `libdg_aac.a` 1,268,994 B
sha256 `87b91956f950dd272c35efd69bcf5b16496a902f78e83d5c440e281ee4bb2ab6`;
FFmpeg 9.0.2 reference PCM; cmake flags `-DDG_BUILD_TESTS=ON
-DDG_VIDEO_ENABLE_OPENH264=ON -DDG_VIDEO_ENABLE_AAC=ON
-DDG_VIDEO_ENABLE_FFMPEG=OFF`.

## Verification

Commands (from the merge worktree/build; env
`DG_VIDEO_ORIGINAL_DIR=C:\dgps4-a55\work\orig_video`,
`DG_MOVIE_AUDIO_PCM_DIR=C:\dgps4-a55\work\fix05_libs\pcm`,
`DG_VIDEO_MOVIE_DIR=C:\dgps4-a55\work\fix05_libs\prepared`):

```
cmake --build C:/dgps4-a55/work/fix05_merge_build --target dg_video_tests dg_video_ps4_tests dg_runtime_tests dg_movie_audio_tests dg_movie_audio_source_tests dg_movie_audio_runtime_tests dg_movie_audio_playback_tests dg_mp4_movie_audio_source_tests dg_ps4_boot_logo_video_tests dg_ps4_boot_logo_present_tests dg_ps4_video_presentation_tests
# build rc=0
```

Fresh final run (`final_logs2`, logs copied to
`reports/evidence/fix05/agent55/`):

| Binary | rc | Checks | Result / key evidence |
|---|---|---|---|
| `dg_video_tests` | 0 | 1,117 | PASS 0 failures |
| `dg_runtime_tests` | 0 | 6,694 | ALL TESTS PASSED; prepared manifest sha256 `1df0c144…7fab`, pack digest `0ad3fad8…18d` |
| `dg_movie_audio_tests` | 0 | 2,755 | PASS 0 failures; FDK vs FFmpeg logo max_abs_diff=4 exact=68.14% snr=87.09 dB; movie0 sha `6c723ebf…`; logo `ca3949c3…` |
| `dg_movie_audio_source_tests` | 0 | 84 | PASS 0 failures; logo 1,946,000 frames; movie0 52,000 frames; no-audio `T_FAM_RULE_CUTIN` fail-closed; prepared movie_68 tail400Zero=1 |
| `dg_movie_audio_runtime_tests` | 0 | 35 | PASS 0 failures |
| `dg_movie_audio_playback_tests` | 0 | 9,780 | PASS 0 failures; prepared FNV `65f1b509c0659983`/`a2d00c698de50b83`/`b0ce52ee0aa98ed8`; logo sha `ca3949c3…` |
| `dg_mp4_movie_audio_source_tests` (new) | 0 | 16,476 | 0 failures; 85 movies (84 audio, 1 no-audio), 16,916,800 frames, 16,642 AUs, 333 seek comparisons, tailZeroFrames=0; prepared 3 files/12 seeks; contract fail-closed + `lastError()` equality checks |
| `dg_ps4_video_presentation_tests` | 0 | 683 | PASS 0 failures |
| `dg_video_ps4_tests` | 0 | 7,014 | PASS; `original-movies: movies=85 failed_movies=0 frames_decoded=1665` |
| `dg_ps4_boot_logo_video_tests` | 0 | 168 | real logo: 1920x1080 24fps 973 frames duration=40.5417 boot_ticks=2482 presented=973; frame0 sha`32731f4b…` |
| `dg_ps4_boot_logo_present_tests` | 0 | 126 | real logo: boot_ticks=2482 uploads=962 presents=2433 movie_draws=2433 movie_skips=0 service_dropped=11 ends=1; mid 2304/2304 non-black; final 0/2304 |

Note: the exhaustive suite prints `tailZeroFrames=1600/768/400` after its
seek loop because the counter is cumulative since `open()` and seek re-reads
the tail; the pre-seek assertion checked the exact expected tail
(800/384/400), matching `dg_movie_audio_playback_tests`.

## Handoff / Next steps

- Owner agent-44: cherry-pick/squash `agent-55/help-fix05` (or take the
  adaptation pattern): keep one `Mp4MovieAudioPcmSource` API — owner's
  `open(demux)` is what this branch adapts `MovieAudioPlayback` to; do not
  merge a43's path-based source file as-is. Include the `lastError()`/
  fail-closed seek fixes (same as agent-34 `481981cc`) and the invalid-seek
  contract checks.
- agent-2 final integration should combine this branch with agent-42
  `75ef9698` (AAC wrapper D1–D4/M1) and agent-50 `9bf32356` (AAC Orbis build
  closure); verify a42's wrapper API matches `mp4_movie_audio_source.cpp`
  (`audioSampleData`, `AacDecoderInfo::outputDelay`) after merge.
- PS4-only TUs (`ps4_runtime_ports.cpp` callback path, a33 `tickBootVideo`)
  were not compiled by the host build: require the Orbis GNM+AAC cross-build
  and ELF closure check; real `sceAudioOut` callback playback, logo audibility
  and on-console timing remain PENDING and unclaimed.
- No build scripts/workflow files changed on this branch (agent-50 owns D6
  closure); no original media committed.

## Round 2 — real Orbis GNM=ON cross-build + ELF closure of the owner-adapter path

### Summary

Second helper round on `fix05` (branch `agent-55/help-fix05`, now `9e6a7d3b`
= round-1 `4272de7d` + clean merge of a50 `9bf32356`). Peer Orbis builds
(a2 `91a2b605…`, a21 `30c7db23…`, a45) compiled the a43 **path-based**
`Mp4MovieAudioPcmSource::open(const std::string&)` variant. This round proves
the **owner-adapter path** (owner a44 `58eb89f8` demuxer-borrowing
`Mp4MovieAudioPcmSource::open(const Mp4Demuxer&, std::string*)` + a33
`d78ed761` boot-logo presentation + a43 `a676018f` playback chain adapted to
it) cross-compiles and links for PS4 with Orbis GNM=ON + OpenH264 v2.6.0 +
FDK-AAC v2.0.3, with the real decode closure present in the ELF.

### Changes (round 2)

- Merged a50 `9bf32356` (FDK-AAC Orbis build closure in
  `scripts/ps4/ci/build-ps4-runtime.sh` / `build-ps4-full-package.sh`,
  workflow pin, `validate-workflow.py`, `write_reproduce.py`, docs/evidence);
  no conflicts, no source/test changes.
- No `src/` or `tests/` edits were needed: the owner-adapter tree compiled for
  PS4 as-is (no PS4-only compile/link fixes required).
- Added evidence under `reports/evidence/fix05/agent55/round2/`:
  `commands.md`, `build-info.txt`, `SHA256SUMS.txt`, `video-closure.txt`,
  `aac-closure.txt`, `elf_closure_a55.json`, `elf_closure_check.txt`,
  `verify_closure_out.txt`, `elf_decode_xrefs_a55.txt`,
  `chain_disasm_a55.txt`, `elf-symbols-key.txt`, `shader-manifest.json`,
  `shader-validate.log`, `orbis-build-console-tail.txt`,
  `host-build-console-tail.txt`, `host_tests/*.log`, and the reproduction
  scripts in `tools/` (`run_build.sh`, `run_host_build.ps1`,
  `verify_closure.py`, `analyze_xrefs.py`, a12's
  `check_elf_decode_closure.py`).

### Verification (round 2)

Toolchain (all downloaded/verified locally, details in `round2/commands.md`):
OpenOrbis v0.5.4 (`toolchain-llvm-18.tar.gz` sha256 `3c7cd5bb…`);
clang/clang++ 20.1.8 + LLD 20.1.8; CMake 4.5.0 + Ninja; glslang 16.7.0
Windows (`33ac5264…`); Python 3.12.10 + PyYAML 6.0.5 + Mako 1.4.3; MinGW GCC
15.2.0 for host builds. OpenH264 source v2.6.0 and FDK-AAC v2.0.3
(`e25671cd…`) pinned as in CI. `build-ps4-runtime.sh` was the only build path
used (`PS4_RENDER_PS4_GNM=ON`, `DG_VIDEO_ENABLE_AAC=ON`,
`DG_VIDEO_ENABLE_OPENH264=ON`).

1. **Real Orbis build** — `bash scripts/ps4/ci/build-ps4-runtime.sh` exit 0:
   `runtime ELF/OELF/eboot + fake PKG complete (28 pkg_validate checks OK)`.
   - OpenH264 Orbis `libdg_openh264_orbis.a`: 680,894 B, sha256
     `b6b52ad12010a8a990d556f65f7deb0d43bc0079bab174b837043ed80328aba6`
   - FDK-AAC Orbis `libdg_aac_orbis.a`: 1,384,316 B, sha256
     `20f965bc21d2f112f14832082a7f7b5316c133f6466d516460688bc393a712e1`
   - libopengnm.a 440,932 B `fd82adff…`; psbc 92,299,671 B `d5f0028b…`;
     7 `.sb` shaders, `shader-manifest.json` sha256 `8cfd506e…` (matches a2).
   - **ELF** `drunken_goddess.elf`: 10,142,000 B sha256
     `47f0e481a8566beeb69c3905f0c514b52eab5a57018139da8a0769606f301607`
     (distinct from a2's a43-path ELF `91a2b605…` 10,142,496 B, as expected).
   - **OELF** 10,391,216 B `d1eeb672…`; **eboot** 8,330,016 B `69e9e507…`
     (fSELF `4f153d1d`); **PKG** 10,944,512 B `6591d178…`, 28/28
     `pkg_validate` OK.

2. **Closure gate** — a12 `check_elf_decode_closure.py drunken_goddess.elf
   --require-openh264 --require-gnm` exit 0: `openh264_compiled=compiled_true`,
   `openh264_create=non_stub_other`, `wels=True/True`, `openh264_ok=True`,
   `gnm_ok=True`; DT_NEEDED `libkernel.so, libScePad.so, libSceAudioOut.so,
   libSceUserService.so, libSceGnmDriver.so, libSceVideoOut.so`.
   Direct stdlib ELF verification (`tools/verify_closure.py`):
   - `ps4OpenH264HookCompiled` @ `0x4cb220` and `aacDecoderCompiled` @
     `0x4b4660` both `55 48 89 e5 b0 01 5d c3` (return true, not OFF stubs).
   - `WelsCreateDecoder` @ `0x4de8d0`, `WelsDestroyDecoder` @ `0x4de910`, and
     `aacDecoder_Open/ConfigRaw/Fill/DecodeFrame/Close/SetParam/GetStreamInfo`
     all defined FUNC in `.text`.
   - Only the demuxer-borrowing `Mp4MovieAudioPcmSource::open(const Mp4Demuxer&,
     std::string*)` overload @ `0x4c7b20` (2007 B) exists; path-based
     `open(std::string const&)` is absent.
   - `_ZTVN2dg5video22Mp4MovieAudioPcmSourceE` @ `0x7a3eb8`: `.rela.dyn`
     `R_X86_64_RELATIVE` slots point at `~D1 0x4c7890`, `~D0 0x4c7af0`,
     `seekTo 0x4c8450`, `readPcm 0x4c8ba0`, `atEnd 0x4c8d20`.

3. **Direct xrefs** (`llvm-objdump -d` + `tools/analyze_xrefs.py`, 20
   decode-library call xrefs):
   - OpenH264: `WelsCreateDecoder` 1 (`OpenH264DecodeHook::resetDecoder`),
     `WelsDestroyDecoder` 3 (`close`/`resetDecoder`), factory
     `createPs4OpenH264DecodeHook` called from `createPs4VideoDecodeHook`,
     `ps4OpenH264HookCompiled` from `queryPs4VideoBackendAvailability`.
   - FDK-AAC: `aacDecoder_Open` 1, `ConfigRaw` 1, `SetParam` 1,
     `GetStreamInfo` 2, `Fill` 2, `DecodeFrame` 2, `Close` 7 — all from
     `AacDecoder` / `AacDecoder::Impl` (`openHandle`, `tryDecode`,
     `replayHistory`, dtor/close/open).
   - Owner-adapter chain: `Ps4RuntimePorts::prepareTitle` passes
     `&Impl::audioRenderCallback` to `Ps4AudioRuntime::openWithCallback`
     (`0xdbf06 leaq 0xd91c0`, `0xdbf1b callq 0x42eb10`);
     `audioRenderCallback` tail-jumps to `mixMovieAudio` (`0xd9237`);
     `mixMovieAudio` calls `MovieAudioGrainFeeder::renderFloat`;
     `VideoService::preloadImpl` -> `MovieAudioPlayback::prepare` ->
     `Mp4Demuxer::openFile` (`0x3d791e`) then
     `Mp4MovieAudioPcmSource::open(Mp4Demuxer const&)` (`0x3d793c`) then
     `MovieAudioGrainFeeder::setSource` (`0x3d7964`);
     `Mp4MovieAudioPcmSource::open` -> `beginAtPresentationFrame` +
     `AacDecoder::open`; `readPcm` -> `decodeNextAccessUnit` ->
     `AacDecoder::decodeAccessUnit`.
   - a33 boot path: `main` lambda -> `Ps4RuntimePorts::tickBootVideo`
     (`0x53e0`); `tickBootVideo` -> `Ps4VideoPresentation::tick` (`0xdf6b7`);
     `playBootLogo` -> `playMovie`.

4. **Host rebuild + static checks after a50 merge** — clean MinGW
   CMake/Ninja configure+build (275 targets, exit 0), all 11 suites PASS with
   the same counts as round 1 (`dg_mp4_movie_audio_source_tests` 16,476;
   `dg_movie_audio_playback_tests` 9,780; `dg_runtime_tests` 6,694;
   `dg_video_tests` 1,117; `dg_ps4_video_presentation_tests` 683;
   `dg_video_ps4_tests` 7,014; `dg_ps4_boot_logo_video_tests` 168;
   `dg_ps4_boot_logo_present_tests` 126; logs in `round2/host_tests/`).
   `validate-workflow.py` OK (57 steps, 4 pinned actions, 0 errors);
   `test_bundle_reference.py` 16 tests OK; `bash -n` OK on all four CI
   scripts.

### Remaining / handoff (round 2)

- The earlier round-1 note that the PS4-only TUs were not compiled is now
  resolved for this branch: `ps4_runtime_ports.cpp`, `ps4_entry.cpp`,
  `runtime_engine.cpp` and `boot_logo_video_backend.cpp` are compiled and
  linked into the Orbis ELF above (GNM=ON, OpenH264+FDK-AAC ON).
- **PENDING on real PS4 hardware**: no console boot/playback was run in this
  slice; `sceAudioOut` callback audibility/timing, GNM on-screen output and
  the 11/973 boot-logo dropped-frame audio-clock question (owned by a48) are
  not claimed here.
- Owner a44 / integrator a2 may choose either API for the final tree; this
  evidence shows the owner-adapter API is PS4-buildable and decode-closed,
  with the same 28/28 package validation and 7-shader GNM stack as the
  path-based variant. The a50 merge commit `9e6a7d3b` can be cherry-picked
  as-is if the owner adopts the a43 path instead.
