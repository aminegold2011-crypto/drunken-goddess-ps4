# PS4 video decode smoke: FFmpeg H.264/AAC + sceVideoOut (task p63)

Status: source, build scripts, host verification and Linux CI job implemented.
The Orbis ELF/OELF/eboot and fake PKG build and import-audit cleanly locally;
the shared decode core decodes real frames and AAC audio from original game
movies on the host and the decoded YUV matches the reference `ffmpeg` CLI
byte-for-byte. **On-device PS4 execution is PENDING** (no PS4 hardware is
attached to this workspace or to GitHub-hosted CI); the exact console steps and
expected markers are in section 9.

Scope: support p25 (real video backend) with a real software H.264/AAC decoder
cross-built for Orbis and a standalone `sceVideoOut` presentation smoke ELF
that decodes a real MP4, converts YUV420p to RGBA8 with the real decoder
linesize/stride and BT.709 limited range, presents it through the existing
triple-buffered `Ps4VideoOutUploader` path, and drives a `Ps4AudioOutClock` A/V
clock hook from decoded AAC. No decode stubs, no synthetic frames and no
clean-room placeholder path are involved; every presented frame comes from the
H.264 bitstream in the input file.

## 1. Deliverables

| Path | Purpose |
| --- | --- |
| `src/video/ps4/video_smoke_decode.h`, `.cpp` | Shared FFmpeg decode core (`SmokeVideoDecoder`, `SmokeAudioDecoder`) used by both the Orbis smoke ELF and the host verifier |
| `src/video/ps4/video_smoke_main.cpp` | PS4 console smoke executable (decode -> BT.709 RGBA8 -> `sceVideoOut`; A/V clock hook; markers/logging) |
| `src/video/ps4/ffmpeg_orbis_compat.cpp` | Orbis compatibility shim: extended libc heap, empty `sysctl`/`sysctlbyname` for FreeBSD-targeted FFmpeg |
| `tools/ps4/video_smoke/ffmpeg_compat/sys/sysctl.h` | Minimal `sys/sysctl.h` for the cross-build (FFmpeg `libavutil` includes it for `target-os=freebsd`) |
| `tools/ps4/video_smoke/video_smoke_host_test.cpp` | Host verifier CLI: real decode + real `dg_video` conversion + clock checks + YUV/RGBA dumps |
| `src/video/CMakeLists.txt` | `DG_BUILD_PS4_VIDEO_DECODE_SMOKE` / `dg_ps4_video_decode_smoke` target, `swresample` link, compat source |
| `scripts/ps4/ci/build-ffmpeg-orbis.sh` | Pinned FFmpeg 6.1.6 static subset cross-build for Orbis |
| `scripts/ps4/ci/build-ps4-video-decode-smoke.sh` | Builds FFmpeg (or reuses `FFMPEG_ORBIS_PREFIX`), CMake target, ELF/OELF/eboot, fake PKG, audits and checksums |
| `scripts/ps4/ci/test-video-decode-host.sh` | Host decode test: builds host FFmpeg 6.1.6, compiles verifier, runs original samples or a synthetic CI clip |
| `.github/workflows/build-ps4.yml` | New `ps4-video` job (Linux CI) |
| `scripts/ps4/ci/validate-workflow.py` | Structural checks for the new job/scripts/pins (63 steps, 0 errors) |
| `reports/tasks/p63.md` | Task report with observed hashes, commands and console-PENDING handoff |

## 2. Architecture and data flow

### 2.1 Decode core (`SmokeVideoDecoder`, `SmokeAudioDecoder`)

The core is compiled from the same sources in the Orbis ELF and the host test.
It uses only `libavformat`, `libavcodec`, `libavutil` and `libswresample` from
the pinned FFmpeg 6.1.6 subset (the host verifier also links `libswscale` because
it is part of the built subset, though decode uses the decoded `yuv420p`
planes directly).

Video path:

1. `avformat_open_input` / `avformat_find_stream_info` on the local MP4
   (`file` protocol + `mov` demuxer).
2. H.264 stream selected by `av_find_best_stream`; decoder opened with
   `avcodec_find_decoder` + `avcodec_open2`; packets are fed with
   `avcodec_send_packet` / `avcodec_receive_frame` in presentation order.
3. `SmokeVideoFrame` carries the real `AVFrame` plane pointers, linesizes
   (`stride` in bytes), raw PTS and PTS relative to the first decoded frame.
   No row repacking happens inside the decoder.
4. `SmokeVideoDecoder::makeFrameView` builds a strided `VideoFrameView`
   (`PixelFormat::Yuv420p`) and rejects odd dimensions, unsupported pixel
   formats, null planes, and linesizes smaller than the tight row width.
5. `SmokeVideoDecoder::frameToRgba8` calls `dg::video::videoFrameToRgba8`
   with default options = **BT.709, limited range** (Y 16..235, Cb/Cr 16..240
   -> full-range RGB, Q16 fixed-point coefficients `76309, 117504, -13975,
   -34925, 138423`, alpha 255). Rows are read using the frame's real
   `stride`/`stride2`/`stride3`, so decoder row padding never leaks into the
   output.

Audio path:

1. `SmokeAudioDecoder` opens the same MP4, selects the AAC stream (if any),
   and decodes all packets to `AVFrame`s.
2. `libswresample` converts to interleaved stereo `S16` at **48000 Hz**
   (channel layout stereo, input layout/rate taken from the decoder context).
3. Each `SmokeAudioChunk` carries PCM frames and PTS relative to the first
   decoded audio frame. A file with no audio stream returns `ok=false` with a
   `no audio stream` diagnostic; callers use the process-clock fallback.
   A track whose AAC samples decode to digital silence still produces chunks
   (see section 5.1 for which original movies are silent).

`SmokeVideoDecoder` never synthesizes a frame; `makeFrameView` and
`frameToRgba8` fail closed with a diagnostic string on any unsupported format
or malformed stride.

### 2.2 PS4 smoke ELF (`dg_ps4_video_decode_smoke`)

Runtime arguments:

| Argument | Meaning |
| --- | --- |
| `--video <path>` | MP4 to decode; default `/app0/sample.mp4` (the fake-PKG staging sample) |
| `--max-frames N` | Stop after `N` decoded/presented frames (`0` = whole file) |
| `--hold-ms N` | Keep the last frame on screen after EOF (default `500` ms) |
| `--no-audio` | Force process-clock pacing even if the file has audio |
| `--log-every N` | Per-frame log cadence (`0` = first, every 120th, last stats) |

Exit codes: `0` PASS, `1` usage error, `2` decoder/dimension/codec open
failure, `3` VideoOut / clock / verification failure.

Presentation path (all existing `dg_video` code, compiled with
`DG_VIDEO_PS4_ORBIS=ON`):

- `Ps4OrbisDirectMemoryAllocator`, `Ps4OrbisVideoOutDevice`,
  `Ps4OrbisVideoClock`, `Ps4VideoOutUploader` with `Ps4VideoOutConfig`:
  `width`/`height` equal the decoded video dimensions (even, <= 1920x1080;
  uniform720 samples are 1280x720), `bufferCount = 3`, format `0x80000000`
  (linear, 32-bit word `0x80000000 | r<<16 | g<<8 | b`), pitch = width pixels
  (the uploader computes the VideoOut buffer attribute through
  `sceVideoOutSetBufferAttribute` and registers 3 direct-memory buffers).
- `openSurface(width, height)` opens the handle, allocates/maps direct memory
  and registers buffers; each decoded frame is converted to tightly packed
  RGBA8 (`width * 4` bytes/row), copied into the free scanout buffer and
  submitted with `sceVideoOutSubmitFlip(..., ORBIS_VIDEO_OUT_FLIP_VSYNC, ...)`
  followed by `sceGnmSubmitDone()` (the uploader owns flip pacing and bounded
  pending queue).
- A/V clock hook: with active audio, `Ps4AudioOutClock` is anchored at the
  first decoded AAC PTS and fed 256-frame grains (5.333 ms each at 48 kHz) as
  the process clock advances; before each upload the ELF waits until
  `audioClock.mediaTimeSeconds() >= frame.ptsSeconds`. The grain content is
  the decoded PCM frame count so the clock's underrun/debt bookkeeping is
  exercised. With no audio (or `--no-audio`) the process clock
  (`Ps4OrbisVideoClock::nowMicros` = `sceKernelGetProcessTime`) is the master
  clock. **This smoke does not call `sceAudioOutOutput`**; it verifies decode
  and the A/V clock hook. Actual audio device playback belongs to the s02
  `sceAudioOut` backend / p25 runtime.
- Teardown calls `uploader.onVideoClosed()` (hold-last-frame, wait pending
  flips, unregister buffers, close handle, release direct memory) and fails if
  the surface is still open.
- Per-frame logging prints `frame`, `pts`, `master`, `key`, real decoder
  `stride` triplet, non-black pixel count, FNV-1a 64 hash of the RGBA8 frame
  and flip count. Final stats print decoded/presented counts, flips, bytes
  copied, clock end, audio grains/PCM frames and first/last frame hashes.
  Success marker: `DG_VIDEO_SMOKE_PASS`; failure marker:
  `DG_VIDEO_SMOKE_FAIL stage=<stage> ...`.

### 2.3 Why FFmpeg and what is enabled

FFmpeg 6.1.6 is configured with `--disable-everything` plus exactly the
decode/present subset needed for the game's H.264/AAC MP4 movies:

- decoders: `h264,aac`
- parsers: `h264,aac`
- demuxer: `mov`
- protocol: `file`
- bitstream filter: `h264_mp4toannexb`
- libraries: `avformat`, `avcodec`, `swscale`, `swresample`, `avutil`
- static only (`--disable-shared --enable-static`), `--enable-asm
  --enable-x86asm` (NASM), `--enable-pthreads`, no network, no programs, no
  docs, no iconv/xlib/zlib/bzlib/lzma/sdl2/avdevice/avfilter/postproc.

`build-ffmpeg-orbis.sh` verifies after build that `config_components.h` has
`CONFIG_H264_DECODER`, `CONFIG_AAC_DECODER`, `CONFIG_H264_PARSER`,
`CONFIG_AAC_PARSER`, `CONFIG_MOV_DEMUXER`, `CONFIG_FILE_PROTOCOL`,
`CONFIG_H264_MP4TOANNEXB_BSF`, that `config.h` has `CONFIG_SWSCALE` and
`CONFIG_SWRESAMPLE`, and that the archives contain `ff_h264_decoder`,
`ff_aac_decoder`, `ff_h264_parser`, `ff_aac_parser`, `ff_mov_demuxer`,
`ff_h264_mp4toannexb_bsf` and `avcodec_send_packet`. The ELF build script
additionally asserts `avcodec_send_packet` is **not** an undefined import of
the final ELF (i.e. FFmpeg is statically linked, not a stub).

Cross-build compatibility details:

- Target triple `x86_64-pc-freebsd12-elf` (OpenOrbis/PS4 ELF ABI); clang is
  passed `-isysroot <OpenOrbis>/lib`-style sysroot flags and links via
  `ld.lld` with OpenOrbis `link.x`.
- `tools/ps4/video_smoke/ffmpeg_compat/sys/sysctl.h` (via `-I` before the
  sysroot) satisfies FFmpeg's FreeBSD-targeted `sys/sysctl.h` include.
- `src/video/ps4/ffmpeg_orbis_compat.cpp` defines
  `sceLibcHeapSize = 0`, `sceLibcHeapExtendedAlloc = 1` and `sysctl` /
  `sysctlbyname` stubs returning `-1` (`ENOENT` semantics), because Orbis libc
  does not provide BSD sysctl and the static FFmpeg libraries reference it.
- CMake target `dg_ps4_video_decode_smoke` links `dg_video` (which carries
  `SceVideoOut`/`SceGnmDriver` and the FFmpeg archives) with
  `-Wl,-T,<PS4_LINKER_SCRIPT>` from `cmake/toolchains/ps4.cmake`.

## 3. Pinned inputs and toolchain

| Input | Pin |
| --- | --- |
| FFmpeg source | `6.1.6`, `https://ffmpeg.org/releases/ffmpeg-6.1.6.tar.xz`, SHA-256 `d4fcb164028dd3beee5d92c0ac72e46aac6973c75ea12dc14de07bf8f407370a` (re-verified from the local cached tarball `C:\dgps4-cache\tools\src\ffmpeg-6.1.6.tar.xz`) |
| OpenOrbis PS4 toolchain | `v0.5.4`, `https://github.com/OpenOrbis/OpenOrbis-PS4-Toolchain/releases/download/v0.5.4/toolchain-llvm-18.tar.gz`, SHA-256 `3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526` (local cached tarball re-hashed and matched) |
| Orbis target | `x86_64-pc-freebsd12-elf`, OpenOrbis sysroot `PS4Toolchain/` (`link.x`, `lib/crt1.o`, `lib/libc.a`, `lib/libc++.a`, `lib/libkernel.so`, `orbis/VideoOut.h`, etc.) |
| CI Linux compiler | Ubuntu `clang-18` / `clang++-18` / `ld.lld-18` / `llvm-nm-18` / `llvm-ar-18` / `readelf` / `ninja-build` / `nasm` / `ffmpeg` (installed by the `ps4-video` job); `python3` runs `build_pkg.py` and `make_ps4_icon.py` |
| Local Windows compiler/tools used for verification | host LLVM `clang version 20.1.8` / `LLD 20.1.8` (`C:\dgps4-cache\tools\llvmbin`), CMake `3.31.6`, Ninja, NASM `3.02`, OpenOrbis `v0.5.4` sysroot, MSYS2 bash; `g++ (GCC) 14.3.0` (rtools45 mingw-w64) for the host FFmpeg/verifier build |
| Reference `ffmpeg`/`ffprobe` CLI | `ffmpeg 9.1-essentials_build-www.gyan.dev` (`ffmpeg.exe` SHA-256 `ed8f66cb877087a96f5bbb40a2944f0e764f2ad8870d5cb647360d912e62bc07`, `ffprobe.exe` SHA-256 `df0199f606faa88e9ad192732a7c3987acfb647663534c297772e17730611a08`) |

Note: FFmpeg's compiled-in `FFMPEG_CONFIGURATION` string includes the install
prefix, so static archive hashes vary with the build/prefix path even with
identical source, flags and compiler major version. The local hashes in
section 6 identify the exact archives linked into the local ELF; CI rebuilds
from the same pinned tarball and flags and records its own hashes in
`build-info.txt`.

## 4. Original movie samples (never committed)

The 85 original movies were extracted from the shipping UE5 pak into
`C:\dgps4-cache\analysis\video\` (task e04 evidence; see
`extracted_manifest.json`). Three uniform720 (1280x720, 24 fps, H.264 High
yuv420p) samples were prepared under `C:\dgps4-cache\analysis\video_smoke\samples\`
by rescaling the extracted originals with FFmpeg 9.1; they are kept outside
git and identified by SHA-256:

| Sample | Source original (manifest index) | Bytes | SHA-256 | Streams |
| --- | --- | --- | --- | --- |
| `movie_00_uniform720.mp4` | `0` `Event/T_EVENT_010_090.mp4` | 129,552 | `2d677fa41f4a842f33502b3148766037e22ea1be4867f6e41b6a7b8b89925275` | H.264 1280x720 24 fps, 26 frames; AAC-LC stereo 48 kHz (decodes to digital silence in source) |
| `movie_51_uniform720.mp4` | `51` `Fam/T_FAM_RULE_CUTIN.mp4` | 100,550 | `727efba09d16524dfac9f49d299e2d5b47a8e45a3c87c3fc7f6aa1cd72d992ac` | H.264 1280x720 24 fps, 42 frames; no audio stream |
| `movie_70_uniform720.mp4` | `70` `Logo/T_PRERENDER_OP_SC.mp4` | 20,171,956 | `bf4044890a1fde39b86eb8e1f38105e112997eb3736e4539171bbbe66e0b600a` | H.264 1280x720 24 fps, 973 frames, 40.541667 s; AAC-LC stereo 48 kHz with real audio (1,946,624 decoded frames, peak 32768) |

An equivalent uniform720 sample can be regenerated from an extracted original
with the reference CLI, for example:

```bash
ffmpeg -hide_banner -loglevel error -y -i "<original-extracted>.mp4" \
  -map 0:v:0 -map 0:a? \
  -vf "scale=1280:720:flags=lanczos,format=yuv420p" \
  -c:v libx264 -preset medium -crf 18 -profile:v high -r 24 \
  -c:a copy -movflags +faststart "<name>_uniform720.mp4"
```

The exact bytes used for the evidence in this document are the cached files
with the SHA-256 values above. Never commit original or derived game media to
git; CI synthesizes a short 1280x720 H.264/AAC clip with the `ffmpeg` CLI only
so the fake PKG has a runnable sample staged at `/app0/sample.mp4`.

## 5. Host-side decode verification

`scripts/ps4/ci/test-video-decode-host.sh` builds (or reuses
`FFMPEG_HOST_PREFIX`) the same FFmpeg 6.1.6 subset natively, compiles
`video_smoke_host_test` against the exact shared sources
(`src/video/ps4/video_smoke_decode.cpp`, `video_convert.cpp`, `video_types.cpp`,
`ps4_audio_clock.cpp`, `audio_clock.cpp`), and runs:

- every `*.mp4` in `PS4_VIDEO_SMOKE_SAMPLES_DIR` (1280x720 expected). A case
  whose only failure is `stage=audio_silence` is automatically rerun with
  `--allow-silent-audio` and the retry is recorded in the same log;
- one `PS4_VIDEO_SMOKE_SAMPLE` with optional `PS4_VIDEO_SMOKE_SAMPLE_ARGS`;
- with neither set (CI default), a 640x360, 24-frame H.264 High + AAC 48 kHz
  synthetic clip generated with the host `ffmpeg` CLI and verified with
  `--expect-width 640 --expect-height 360 --expect-audio`.

The verifier fails closed on: codec/pixel format/dimension mismatch, PTS
non-monotonicity, frame-count mismatch (`declared_frames` vs decoded), alpha
!= 255, no non-black frame, all frames identical, decode errors, audio
silence (unless allowed), missing audio when expected, `Ps4AudioOutClock`
grain/content mismatch (`clock_end` must equal first audio PTS + grains *
256/48000 within 1e-6) and missing audio when `--expect-audio` is given. It
prints `DG_VIDEO_HOST_DECODE_PASS ...` only after all checks pass.

Observed local commands (Windows + MSYS2 bash + rtools45 MinGW g++ 14.3.0;
host FFmpeg 6.1.6 already at `C:\dgps4-cache\tools\ffmpeg-host`):

```bash
export PATH="/c/rtools45/x86_64-w64-mingw32.static.posix/bin:$PATH"
export CC=gcc CXX=g++ AR=ar NM=nm RANLIB=ranlib STRIP=strip
export FFMPEG_HOST_PREFIX=/c/dgps4-cache/tools/ffmpeg-host
export PS4_VIDEO_SMOKE_SAMPLES_DIR=/c/dgps4-cache/analysis/video_smoke/samples
export PS4_VIDEO_SMOKE_OUT_DIR=/c/dgps4-cache/results/p63/host-samples
export PS4_VIDEO_SMOKE_BUILD_ROOT=/c/dgps4-cache/tools/video-host-test
cd /c/dgps4-a44/repo && bash scripts/ps4/ci/test-video-decode-host.sh
```

Also verified:
- auto-building host FFmpeg 6.1.6 from the pinned tarball
  (`FFMPEG_HOST_PREFIX` unset, `FFMPEG_HOST_TARBALL` pointing at the cached
  `ffmpeg-6.1.6.tar.xz`) and running the default synthetic clip -> PASS, 24
  frames, `first_fnv64=c3b645380b523bdf`, `last_fnv64=20a77222812b754d`,
  audio `chunks=47 frames=48128 grains=188 clock_end=1.002667` ->
  `results/p63/host-autobuild/`;
- original extracted movie 0 (1320x600, stride `1328/664/664`,
  `--expect-width 1320 --expect-height 600 --allow-silent-audio`) and original
  movie 51 (1920x1080, `--expect-width 1920 --expect-height 1080
  --expect-no-audio`) via `PS4_VIDEO_SMOKE_SAMPLE` with
  `PS4_VIDEO_SMOKE_SAMPLE_ARGS` -> PASS (logs in `results/p63/host-original-movie-00/`
  and `host-original-movie-51/`).

### 5.1 Observed host results (local evidence, `C:\dgps4-cache\results\p63\`)

| Sample / original | Frames (declared) | Stride Y/U/V | Non-black / changed frames | First -> last FNV-1a 64 | Audio |
| --- | --- | --- | --- | --- | --- |
| `movie_70_uniform720.mp4` (1280x720) | 973 (973) | 1280/640/640 | 961 / 961 | `ba1e9713046cfd51` -> `00a287b3051f8383` | AAC 48 kHz stereo: chunks 1901, frames 1,946,624, grains 7604, `clock_anchor=0.000000`, `clock_end=40.554667`, `nonzero=3,839,283`, `peak=32768` |
| `movie_00_uniform720.mp4` (1280x720) | 26 (26) | 1280/640/640 | 26 / 25 | `0cd38f149de95667` -> `4d7c5cfb88d48811` | AAC stream present but source PCM is digital silence (`nonzero=0`, `peak=0`); chunks 51, frames 52,224, grains 204, `clock_end=1.088000`; PASS only with `--allow-silent-audio` (script auto-retry) |
| `movie_51_uniform720.mp4` (1280x720) | 42 (42) | 1280/640/640 | 42 / 19 | `600508bcec612383` -> `b20be7043d5ed1e2` | No audio stream -> `DG_VIDEO_HOST_DECODE_AUDIO none`, process-clock fallback |
| Original movie 0 `T_EVENT_010_090.mp4` (1320x600) | 26 (26) | **1328/664/664** (aligned) | 26 / 23 | `a5909aaac177d785` -> `a7632c378d228fc1` | AAC digital silence (`nonzero=0`); `--allow-silent-audio`, `clock_end=1.088000` |
| Original movie 51 `T_FAM_RULE_CUTIN.mp4` (1920x1080) | 42 (42) | 1920/960/960 | 42 / 21 | `6b0cc03af0564b83` -> `518324b6da333b93` | No audio stream |

Host summary/check files: `host-samples/host-test-summary.txt` (cases_pass=3
cases_fail=0), `host-original-movie-00/host-test-summary.txt`,
`host-original-movie-51/host-test-summary.txt`; logs are per-case
`case-*.log` and `SHA256SUMS.txt` covers each output directory.

### 5.2 Bit-exact YUV and BT.709 RGBA reference checks

For frame 0 of each sample the verifier's `--dump-yuv0` (tightly packed
Y/U/V built from the decoder's strided planes) was compared with the reference
FFmpeg 9.1 CLI decode:

```bash
ffmpeg -hide_banner -loglevel error -y -i <sample>.mp4 -frames:v 1 \
  -pix_fmt yuv420p -f rawvideo <sample>.ffmpeg.yuv0
cmp <sample>.yuv0 <sample>.ffmpeg.yuv0
```

Observed (`C:\dgps4-cache\results\p63\reference\reference-check.txt`):

| Sample | Host YUV0 SHA-256 == ffmpeg CLI SHA-256 | Host RGBA0 SHA-256 | RGBA bytes |
| --- | --- | --- | --- |
| `movie_70_uniform720.mp4` | `fd5e93612186cd7ff334fb30f25afd7907e68c9b699bcea65636fb3575af5059` (IDENTICAL) | `0b0f521eb106fc30e1cae58795cbe337960ca10cf1159b4960a5a0c3fe91f91f` | 3,686,400 |
| `movie_00_uniform720.mp4` | `624d910f9cce14de2afac9efb8f6fc5d1a3bba1b0778675f470224541fe12402` (IDENTICAL) | `41d8efe4f5d83f81a7aadde884a6a5be87a9e0e7cb7e2f6fc22a69767f2ac375` | 3,686,400 |
| Original movie 0 (1320x600, stride 1328) | `e0a5318664d3fb0d931217afa5063bdea528ce043ad4043e1281bea714448f17` (IDENTICAL) | `f8d44154bd6e6579c5e827b6dd3d86297b6572c63334bad7bdf7999b7bf372ff` | 3,168,000 |

Independent recomputation of frame 0 RGBA from the tight YUV0 file using the
BT.709 limited-range Q16 formula (Y 16..235 -> 0..255, Cb/Cr 16..240 ->
-128..127, alpha 255) matched the host RGBA0 dump **byte-for-byte** on all
three cases (`rgb_mismatch_px=0`, `alpha_mismatch_px=0`), confirming both the
range/matrix and that strided rows (including 1320->1328 padding) do not affect
output.

## 6. Orbis build and artifacts

### 6.1 Commands

Standalone FFmpeg Orbis build (called automatically by the smoke builder when
`FFMPEG_ORBIS_PREFIX` is unset):

```bash
bash scripts/ps4/ci/build-ffmpeg-orbis.sh
# env: OO_PS4_TOOLCHAIN (or OPENORBIS_ROOT), FFMPEG_ORBIS_PREFIX,
#      FFMPEG_ORBIS_BUILD_ROOT, PS4_CLANG/PS4_CXX/PS4_AR/PS4_NM/
#      PS4_RANLIB/PS4_STRIP, NASM, JOBS, FFMPEG_ORBIS_TARBALL, FFMPEG_ORBIS_FORCE=1
```

Observed locally: `rc=0`, configure/build/install logs under
`C:\dgps4-cache\tools\ffmpeg-orbis-ci\logs\`, installed static libraries and
headers in `C:\dgps4-cache\tools\ffmpeg-orbis-ci\prefix\`, and
`build-info.txt` copied to the artifacts as `ffmpeg-orbis-build-info.txt`.

Smoke ELF/OELF/eboot + fake PKG build:

```bash
# Example local Windows/MSYS invocation (prepend python + cmake + git dirs);
# on Linux CI the script uses system tools and CI env automatically.
export PATH="/c/hostedtoolcache/windows/Python/3.12.10/x64:/c/ProgramData/Chocolatey/bin:/c/Program Files/Git/cmd:$PATH"
export OO_PS4_TOOLCHAIN=/c/dgps4-cache/tools/openorbis-extract/OpenOrbis/PS4Toolchain
export PS4_OUT_DIR=/c/dgps4-cache/artifacts/p63
export PS4_BUILD_ROOT=/c/dgps4-cache/tools/ps4-video-build
export PS4_CLANG=/c/dgps4-cache/tools/llvmbin/clang.exe PS4_CXX=/c/dgps4-cache/tools/llvmbin/clang++.exe
export PS4_LD=/c/dgps4-cache/tools/llvmbin/ld.lld.exe PS4_AR=/c/dgps4-cache/tools/llvmbin/llvm-ar.exe
export PS4_NM=/c/dgps4-cache/tools/llvmbin/llvm-nm.exe PS4_RANLIB=/c/dgps4-cache/tools/llvmbin/llvm-ranlib.exe
export PS4_STRIP=/c/dgps4-cache/tools/llvmbin/llvm-strip.exe
export FFMPEG_ORBIS_PREFIX=/c/dgps4-cache/tools/ffmpeg-orbis-ci/prefix
export PS4_VIDEO_SMOKE_SAMPLE=/c/dgps4-cache/analysis/video_smoke/samples/movie_70_uniform720.mp4
export CMAKE="/c/Program Files/CMake/bin/cmake.exe"
export PYTHON=/c/hostedtoolcache/windows/Python/3.12.10/x64/python.exe
cd /c/dgps4-a44/repo && bash scripts/ps4/ci/build-ps4-video-decode-smoke.sh
```

`build-ps4-video-decode-smoke.sh` writes ELF, OELF, eboot, fake PKG, logs,
`build-info.txt` and `SHA256SUMS.txt` under `$PS4_OUT_DIR`; exits non-zero on
any audit failure. It does not execute on console hardware (`hardware_run=pending`).

### 6.2 Observed local artifacts (`C:\dgps4-cache\artifacts\p63\`)

Local run staged `movie_70_uniform720.mp4` (`sample_staged=yes`, sample SHA-256
`bf404489...b600a`) as `sample.mp4` in the fake PKG.

| Artifact | Bytes | SHA-256 |
| --- | --- | --- |
| `dg_ps4_video_decode_smoke.elf` | 4,455,400 | `aa654660009fa347caab26870c5198101dcf2cc8fcf63fe1730041065d2b3976` |
| `dg_ps4_video_decode_smoke.oelf` | 4,638,792 | `f825de9fb5aea29ab8fbfdec13ec2ea951f9c40d8ba0b4af502556d428fffb39` |
| `dg_ps4_video_decode_smoke.eboot.bin` | 4,060,784 | `151b2b059e9e2449d63a889cd3e60451779544eb22f170d6b3d1179b8e36bafc` |
| `IV0000-DGOD00005_00-DRUNKENGODDESS00.pkg` | 26,673,152 | `73749bff7578872ca0b0375a32da30f71f3a8605ed56b7f7d8b9c7e670a40bd0` |

ELF checks (`build-info.txt` / logs):

- `readelf`/`llvm-readobj` header: ELF64, `EM_X86_64`, type `SharedObject`
  (PIE/DYN), entry `0x55A78`, 9 program headers (`readelf-header.txt`).
- `DT_NEEDED`: `libkernel.so`, `libSceVideoOut.so`, `libSceGnmDriver.so`.
- 65 total undefined imports, 16 `sce*` imports, 0 unresolved: every import
  is exported by the stub libraries (`import-audit.txt`: `needed_libs=...`,
  `imports_total=65`, `sce_imports=16`, `unresolved_imports=0`). Required
  VideoOut/GNM/kernel imports include `sceVideoOutOpen/Close/SetBufferAttribute/
  RegisterBuffers/UnregisterBuffers/SubmitFlip/SetFlipRate/GetFlipStatus/
  IsFlipPending`, `sceGnmSubmitDone`, `sceKernelAllocateDirectMemory/
  MapDirectMemory/ReleaseDirectMemory/GetDirectMemorySize/GetProcessTime/
  Usleep`.
- Static-link checks: `avcodec_send_packet` is not an undefined import;
  markers `DG_VIDEO_SMOKE_PASS`, `DG_VIDEO_SMOKE_FAIL`, `video-decode-smoke`
  are present in the ELF; `readoelf -h` reports `SCE Executable (ASLR)` /
  `EM_X86_64`.
- `create-fself` wrapped the ELF into `.oelf` + `eboot.bin` (magic `4f153d1d`).
- Fake PKG: title id `DGOD00005`, content id
  `IV0000-DGOD00005_00-DRUNKENGODDESS00`; `build_pkg.py` / `pkg_validate`
  reported **28 `[OK]`, 0 `[FAIL]`**; staged files include `eboot.bin`,
  `sample.mp4`, `sce_module/libc.prx`, `sce_module/libSceFios2.prx`,
  `sce_sys/about/right.sprx`, `sce_sys/icon0.png`, `README.txt`. This is an
  unsigned OpenOrbis-style fake PKG for homebrew loaders, not a retail PSN
  installable package.

FFmpeg 6.1.6 Orbis static libraries linked into the ELF (local build, see
`build-info.txt`):

| Library | Bytes | SHA-256 |
| --- | --- | --- |
| `libavformat.a` | 691,650 | `81924970840d262955473d21ec7d09577acfbeef0f3a0a66e73296707bbef2bc` |
| `libavcodec.a` | 3,332,044 | `8d95ecc9fcb26279b32b7980e6745ecbc6ceed0ad9907b2f8eb3b66e2e225e11` |
| `libswscale.a` | 1,570,092 | `65a027c995421fd22f0157180807f826d7bfdc694d185fcbbfed09b8d10d568f` |
| `libswresample.a` | 233,350 | `3c44fed7a49cceb4a0d820c1c5fc8c8060697e89d37b4aa67738f30345da2a80` |
| `libavutil.a` | 1,471,546 | `15b6143dfa13145ed28e15d05e962ded75ad4ca161cd6ef8d36d26765171fd5c` |

Local `build-info.txt` records `compiler=clang version 20.1.8`,
`linker=LLD 20.1.8 (compatible with GNU linkers)`, `cmake=cmake version
3.31.6`, `cmake_generator=Ninja`, `ffmpeg_tarball_sha256=d4fcb164...f407370a`,
and `hardware_run=pending`. Logs: `cmake-configure.log`, `cmake-build.log`,
`ffmpeg-orbis-build.log`, `dg_ps4_video_decode_smoke.pkg-build.txt`,
`readelf-*.txt`, `imports.txt`, `import-audit.txt`, `create-fself.log`,
`SHA256SUMS.txt`.

## 7. Linux CI (`ps4-video` job)

`.github/workflows/build-ps4.yml` adds `ps4-video` (ubuntu-latest, timeout 60
min) with pinned actions and no secrets:

1. checkout + cached OpenOrbis v0.5.4 toolchain (`install-openorbis-ci.sh`);
2. `apt-get install clang-18 lld-18 binutils ninja-build nasm ffmpeg` plus
   `install-pkgtool-compat-ci.sh` (libssl1.1 for PkgTool.Core);
3. generate a synthetic 1280x720, 24 fps, 2 s H.264 High + AAC-LC stereo
   48 kHz clip with the `ffmpeg` CLI into `$RUNNER_TEMP` (CI-only runnable
   sample; original movies are never committed);
4. `PS4_VIDEO_SMOKE_SAMPLE=<synthetic clip> bash scripts/ps4/ci/build-ps4-video-decode-smoke.sh`
   (cross-builds FFmpeg 6.1.6 for Orbis via `build-ffmpeg-orbis.sh`, CMake +
   Ninja builds `dg_ps4_video_decode_smoke`, produces ELF/OELF/eboot + fake
   PKG with the synthetic sample staged at `/app0/sample.mp4`);
5. `PS4_VIDEO_SMOKE_OUT_DIR=$PS4_OUT_DIR/host-decode bash scripts/ps4/ci/test-video-decode-host.sh`
   (builds host FFmpeg 6.1.6 from the same pinned tarball and runs the default
   synthesized H.264/AAC clip -> `DG_VIDEO_HOST_DECODE_PASS`);
6. upload artifact `ps4-video-<run_id>-<run_attempt>` containing
   `$PS4_OUT_DIR` (including `host-decode/`) and a job summary with
   `build-info.txt`, host summary, checksums and PKG validation tail.

`python scripts/ps4/ci/validate-workflow.py` passes locally:
`validate-workflow: checked .github/workflows/build-ps4.yml (63 steps, 4
pinned actions, toolchain v0.5.4, 0 error(s))` -> `validate-workflow: OK`.

Local limitation: this Windows VM cannot run Linux-only OpenOrbis binaries
(`bin/linux/*`) or Docker Linux containers/WSL2; the script's Linux paths are
verified by shell static checks and the same script run under MSYS2 bash with
host LLVM 20.1.8 + OpenOrbis Windows `bin/windows/*` tools. The GitHub Actions
run itself is queued for the next branch push/PR and is not claimed as executed
here.

## 8. Audio clock behavior and known limitations

- `Ps4AudioOutClock` is anchored at the first AAC PTS (`clock_anchor=0.000000`
  for all sampled movies) and advanced by 256-frame grains at 48 kHz. Host
  checks observed `clock_end = 40.554667 s` for movie 70 (40.541667 s video
  duration), 1.088000 s for the ~1.08 s movie 0, matching
  `grains * 256 / 48000` exactly within 1e-6.
- The smoke ELF pumps grains based on process time and sleeps 1 ms between
  PTS checks; it does not open an audio output device or call
  `sceAudioOutOutput`. Real device audio output and sync remain with the s02
  audio backend / p25 runtime; this ELF validates the decode -> clock hook
  contract.
- Many original movies have silent AAC tracks (observed on indices
  0, 1, 10, 20, 30, 40, 60, 80; verified nonzero=0); index 51 has no audio
  stream; index 70 (`Logo/T_PRERENDER_OP_SC`) has real audio. Do not treat
  `audio_silence` on silent source movies as a decoder failure; p25 should
  use movie 70 or a real-audio sample for audio-path checks.
- Only H.264/yuv420p video and AAC-LC audio with `mov/mp4` demuxing are
  supported by this smoke. Other codecs/pixel formats fail closed with a
  diagnostic; no hardware decode (`sceVideodec2`) or `sceAvPlayer` is used.
- The smoke presents through the s05 standalone linear triple-buffer
  `Ps4VideoOutUploader` path (`src/video/ps4_videoout*`), not the s10 GNM
  renderer path; GNM shader/texture presentation is covered by the separate
  renderer tasks.

## 9. Console-PENDING steps (PS4 hardware not available here)

No PS4 hardware was executed in this workspace or CI. To close the
on-device verification:

1. Build or download the `ps4-video-*` CI artifact (or the local
   `C:\dgps4-cache\artifacts\p63\` set). Confirm `SHA256SUMS.txt` against the
   files and note the ELF SHA-256 (`aa654660...b3976` for the local build).
2. Copy a sample onto the PS4 filesystem. The CI fake PKG already stages a
   synthetic 2 s 1280x720 H.264/AAC clip as `/app0/sample.mp4`, so the
   packaged ELF can run with no arguments. For original-movie evidence, stage
   `movie_70_uniform720.mp4` (or another uniform720 sample) at
   `/app0/sample.mp4` or pass `--video /data/<sample>.mp4`.
3. Launch the fake PKG (or eboot) through an OpenOrbis-compatible homebrew
   loader on the PS4 and capture stdout/stderr to a file (telnet/netcat or
   loader log). Example invocation:
   `dg_ps4_video_decode_smoke --video /app0/sample.mp4 --log-every 60`.
4. Confirm the log contains:
   - `video-decode-smoke: opened ... codec=h264 pix_fmt=yuv420p 1280x720 ...`
   - `video-decode-smoke: audio codec=aac input=48000Hz/2ch ...` (for movie 70
     / CI synthetic) or `clock=process (video-only fallback)` (movie 51);
   - `video-decode-smoke: videoout open handle=... buffers=3 ... format=0x80000000`
   - `video-decode-smoke: frame=... stride=1280/640/640 nonblack_px=... fnv64=...`
   - `video-decode-smoke: stats ... flips_submitted=... clock_end=...`
   - `DG_VIDEO_SMOKE_PASS frames=<n> ... first_fnv64=... last_fnv64=...`
   - process exit code `0`.
5. Expected hashes for full runs (host-observed on the same FFmpeg 6.1.6
   decoder; confirm bit-exactness on console): movie 70 full 973 frames ->
   first `ba1e9713046cfd51`, last `00a287b3051f8383`, clock_end ~40.554667 s,
   audio_grains 7604; movie 00 (silent source) 26 frames -> first
   `0cd38f149de95667`, last `4d7c5cfb88d48811`; movie 51 42 frames -> first
   `600508bcec612383`, last `b20be7043d5ed1e2`. Use `--max-frames` for a
   shorter smoke and record the observed last hash instead.
6. Capture visual evidence: HDMI capture or Remote Play screenshot of the
   displayed frame(s) showing real non-black image content changing across
   frames (e.g. movie 70 opening; synthetic `testsrc2` pattern), and confirm
   no `DG_VIDEO_SMOKE_FAIL stage=...` line / non-zero exit code.
7. Attach the console log, screenshot(s), loader used, PS4 firmware and
   matched `build-info.txt` to the follow-up p63/p25 console-verification note.
   If it fails, preserve `stage=decoder_open`, `dimensions`, `videoout_open`,
   `upload`, `audio_clock`, `teardown` diagnostics and the exact sample
   SHA-256.

## 10. Quick reproduction checklist

1. `bash scripts/ps4/ci/test-video-decode-host.sh` (host auto-build + synthetic
   test) -> expects `DG_VIDEO_HOST_TEST_PASS`.
2. With samples: set `PS4_VIDEO_SMOKE_SAMPLES_DIR` to the cached uniform720
   samples and run the same script -> expects `DG_VIDEO_HOST_TEST_PASS
   cases=3`.
3. `bash scripts/ps4/ci/build-ps4-video-decode-smoke.sh` on Linux CI (or
   local MSYS env above) -> expects `status=ok`, ELF imports 65 / 16 `sce*` /
   unresolved 0, fake PKG `pkg_validate` 28 `[OK]`, `hardware_run=pending`.
4. `python scripts/ps4/ci/validate-workflow.py` -> expects `OK`.
5. On PS4 (pending): run the artifact as in section 9 and capture
   `DG_VIDEO_SMOKE_PASS` + visual evidence.
