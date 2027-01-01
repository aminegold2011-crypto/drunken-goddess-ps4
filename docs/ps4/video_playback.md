# PS4 video playback design (task c09)

> **Historical wave 1-4 clean-room design.** Wave-5 real video work
> (OpenH264/FFmpeg decode, VideoOut/A-V sync, smoke ELFs) exists only on task
> branches (`p25`, `p63`, etc.) and has not run on PS4 hardware. Current
> status: [project_status.md](../project_status.md); wave-5 plan:
> [real_port_plan.md](real_port_plan.md); release notes:
> [RELEASE_NOTES.md](../RELEASE_NOTES.md).

Status: research + recommended design, 2026-12-29, agent-33 (task c09).
Scope: how the clean-room PS4 port of Drunken Goddess Reflux should play the
original game's movies. Evidence comes only from the original Windows UE5 build
(`C:\dgps4-cache\original`), public toolchain/API headers, and public homebrew
projects cited below. No iOS-port artifact was read or referenced.

## 1. Recommendation (short version)

**Primary path (v1, build this): host-prepared 720p H.264/AAC derived movie pack
+ FFmpeg software decode + `sceVideoOut` linear scanout buffers + `sceAudioOut`
audio clock.**

- The original game ships 85 MP4 movies (H.264/AVC + AAC-LC, 461.59 MiB, up to
  2560x1440). A host-side preparation tool carves them from the `.pak`, then
  transcodes them to a deterministic derived pack at 720p (1280x720 canvas,
  letterboxed, H.264 High@L4.0, AAC-LC 128 kbps 48 kHz stereo, `+faststart`,
  no B-frames). Measured on the host: 105.27 MiB total (22.8% of source size),
  85/85 files valid and decodable.
- On PS4, a minimal static FFmpeg build (libavformat/libavcodec/libswscale/
  libswresample; mov demuxer, H.264 + AAC decoders) decodes each clip to
  NV12/yuv420p. A small presenter converts to 32-bit linear frames and flips
  them full-screen through `sceVideoOut` triple buffers. Audio is converted to
  S16 stereo 48 kHz and played through `sceAudioOut`; the audio device timeline
  is the master clock for frame pacing. A monotonic process clock is used only
  for video without audio (one movie has no audio track).
- This path needs no privileged module loading and no undocumented API. Every
  PS4 API it calls has a real prototype in OpenOrbis, and a public homebrew
  project (`ps4-cast`) reports it working on-device (GoldHEN 11.00): FFmpeg
  software decode works, 720p software playback is its supported envelope, and
  1080p60 hardware decode is its high end.

**Optional acceleration tier (v2, behind a runtime capability probe):**
`sceVideodec2` GPU H.264 decode for GoldHEN-privileged homebrew, using the
reverse-engineered ABI and FFmpeg's `h264_mp4toannexb` bitstream filter. This
is public, working evidence of 1080p60 H.264 decode, but it requires privileged
PRX loading, private structs, an 8 MiB decode-thread stack, direct memory, and
careful GPU fencing. It is not required for v1 and must fall back cleanly to
the software path.

**Rejected / fallback only:**

- `sceAvPlayer`: rejected as a dependency. OpenOrbis ships only empty void
  stubs, and public on-device evidence reports zero decoded frames under an
  unprivileged homebrew profile (entitlement wall).
- Pre-decoded JPEG frame sequences: fallback only (boot/logo or emergency
  subset), not the primary pack. Estimates and measurements are in section 7.
- GCM/GNM texture streaming: not exposed by public OpenOrbis headers; use
  `sceVideoOut` scanout buffers instead. See section 5.

## 2. Original movie inventory (confirmed evidence)

All numbers below were measured from the original Windows files in
`C:\dgps4-cache\original` using temporary analysis scripts (not committed)
and host FFmpeg 9.0.2 (essentials build, `imageio-ffmpeg` binary). Originals
are never committed to git.

### 2.1 Where the movies are and how many

- The movies are raw MP4 byte sequences stored in
  `PUKEY_GODDESS_SHOT_TRICK/Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.pak`
  (592,471,391 bytes). Scanning that `.pak` finds **85** files starting with
  `ftypmp42` (plus one unrelated coincidence of the 4-byte `ftyp` pattern at
  offset 78,677,072 that is not a valid box; it is excluded by box-size
  validation).
- Each movie is carved exactly by parsing ISO-BMFF top-level boxes
  (`ftyp`, `moov`, `uuid`, `free`, `skip`, `mdat`) from the `ftyp` offset.
  Carved sizes sum to **484,012,981 bytes = 461.59 MiB**.
- Byte-signature scan of the `.pak`: `avc1` x85, `mp4a` x84, `ftypmp42` x85,
  `moov` x85, `mdat` x85. The `.ucas` has no `ftyp`/`avc1` movie files; its
  scattered `moov`/`MP4`/`BK2` substring matches are not valid movie
  containers. All 85 carved, FFmpeg-valid MP4s are in the `.pak`.
- No other movie container/codec evidence was found: no Bink (`BK2`/`KB2` hits
  in the `.pak` are 3-byte coincidences, not valid Bink headers), no WebM/VP9,
  no HEVC/AV1 movie streams. The original executable's strings point to UE5's
  ElectraPlayer MP4/ISOBMFF path (`ElectraPlayer::MP4 Playlist`,
  `Electra ISOBMFF video/audio loader`, `VideoDecoderH264_DX.cpp`,
  `VideoDecoderH265_DX.cpp`, `/Script/MoviePlayer`, `/Script/MediaAssets`,
  `ComicMediaTexture`). H.265 strings exist in the engine plugin, but no H.265
  movie file exists in the shipped data; all 85 movies are H.264.

### 2.2 Codecs, resolutions, frame rates, durations

Host decode validation: every one of the 85 carved MP4s decoded with
`ffmpeg -v error -i <file> -f null -` with return code 0 and empty stderr
(85/85 OK, 39.12 s total wall time on the host). FFmpeg stream probe reports:

- Video: **H.264/AVC, 8-bit 4:2:0 (`yuv420p`)** in all 85 files.
  - 68 files Main profile: 66 x 2560x1440 Main@L5.0, 1 x 1920x1080 Main@L4.2
    (no audio), 1 x 1320x600 Main@L3.1.
  - 17 files High profile: 1920x1080 High@L4.2 (7 at 24 fps, 10 at 30 fps).
- Frame rate: 24 fps (75 movies; one of them is 24.01 fps measured) and 30 fps
  (10 movies). Display output is 60 Hz, so 30 fps maps to 2 vblanks/frame and
  24 fps to a 2/3 vblank cadence paced by timestamps.
- Audio: **AAC-LC (object type 2), 48 kHz, stereo** in 84 of 85 files
  (`AudioSpecificConfig=0x1190`). Index 51 (1920x1080, 1.75 s, 42 frames) has
  **no audio track**. Aggregate audio is 16,642 AAC frames (~355.03 s).
- Duration: 356.78 s total (5:57). 30 clips are under 2 s, 48 are 2-10 s, and
  7 are 10 s or longer. Longest are the three ending movies: indices 68, 69,
  70, each 40.576 s, 1920x1080 High@L4.2 24 fps, 973 frames, 33 keyframes;
  sizes 83,715,183 / 83,685,215 / 53,918,832 bytes.
- Frame counts: 8,811 video frames total, 335 keyframes total.
- MP4 layout: 84 files are fast-start (`moov` before `mdat`: `ftyp, moov,
  uuid, free/skip, mdat` or without `free`). Index 51 is `ftyp, uuid, mdat,
  moov` (moov at end, video only); parsers and the carver must allow moov
  after mdat. Only index 0 has a `ctts` (composition offset) table (14 entries);
  the other 84 have no `ctts`, so for them decode order equals presentation
  order. Derived re-encodes should use `-bf 0` to keep that property.
- Bitrate: 10.85 Mbps average across the set; highest file-average is index 13
  (17.96 Mbps). The three largest files are the endings above; next largest is
  index 4 (21,125,210 bytes, 10.07 s, 1080p High@4.2 30 fps).

Per-class summary (confirmed, byte sums match 484,012,981):

| Count | Resolution | Codec profile/level | FPS | Total dur (s) | Total bytes | Notes |
|---:|---|---|---:|---:|---:|---|
| 1 | 1320x600 | H.264 Main@3.1 | 24 | 1.109 | 1,265,876 | index 0, only ctts/B-frame file |
| 1 | 1920x1080 | H.264 Main@4.2 | 24 | 1.750 | 653,707 | index 51, video only, moov at end |
| 7 | 1920x1080 | H.264 High@4.2 | 24 | 153.941 | 264,962,394 | includes endings 68/69/70 |
| 10 | 1920x1080 | H.264 High@4.2 | 30 | 52.096 | 91,067,226 | |
| 66 | 2560x1440 | H.264 Main@5.0 | 24 | 147.883 | 126,063,778 | one measures 24.01 fps |
| **85** | | | | **356.779** | **484,012,981** | 461.59 MiB |

SHA-256 values for reference (full per-file hash list is reproducible with the
carver; manifest digest over all 85 `(index, size, sha256)` entries is
`b45801b97ffa31ed3d909620b6cb5ac806d3fb04c2f792e2e55d683937febcad`):

- index 0: `6a3a400293abac597c005ab48116e9380af06002ffadc2f872a149e7b6a6e68d`
- index 51: `0e528c17f39fa6115fa473a7fffd34d618ccd53f2f9773d437017833639cf604`
- index 68: `3fa300817f7a11313616ba2a15ac6532c5d9fb3531c2098c23875c90f2882423`

### 2.3 Asset-name hints from the IoStore table of contents

Scanning ASCII strings in `PUKEY_GODDESS_SHOT_TRICK-Windows.utoc` finds movie
related package names: `MP_Logo_Video`, `MP_Logo_Video_Mat`, `MP_Comic_Movie`,
`MT_Comic_Movie`, `MP_MainGame_Runskill_Video`, `CT_MovieSource_Fam_V3`,
`CT_MovieSource_Fam_V3_Demo`, `DA_ComicMovie_*` (11 entries:
`DA_ComicMovie_Title`, `DA_ComicMovie_Corrido`, `DA_ComicMovie_EV010_090`,
`DA_ComicMovie_EV030_030`, `DA_ComicMovie_Painful`,
`DA_ComicMovie_PlayerBloodVomit`, `DA_ComicMovie_PukeyCorrido`,
`DA_ComicMovie_SpecialArt000/010/020/030`), `CS_Comic_*` sequences (4
entries), `T_ENDING_000/010/.../100` textures (11 entries),
`VideoPlayerMaterial`, `DefaultMediaTexture`, plus generic `Logo`, `Movie`,
`Media`, `MediaPlate`. These confirm the game uses UE5 MoviePlayer / MediaPlate
/ MediaTexture flows (logo, comic cutscenes, runskill video, endings).

The exact mapping from each of the 85 MP4 indices to a package/trigger is not
resolved in this task (it needs uasset/property parsing); see Handoff. The
inventory table in Appendix A is keyed by extraction index so later tasks can
attach names.

## 3. PS4 APIs available to OpenOrbis (cited evidence)

OpenOrbis repository: `https://github.com/OpenOrbis/OpenOrbis`, commit
`0a1aaf9dd4a92695538bdeb09fb056d06dd11725` (header tree inspected from a
sparse clone). Findings:

- **VideoOut: real prototypes exist.** `include/orbis/VideoOut.h` declares
  `sceVideoOutOpen`, `sceVideoOutClose`, `sceVideoOutSetBufferAttribute`,
  `sceVideoOutRegisterBuffers`, `sceVideoOutUnregisterBuffers`,
  `sceVideoOutSubmitFlip`, `sceVideoOutSetFlipRate`, `sceVideoOutAddFlipEvent`,
  `sceVideoOutGetFlipStatus`, `sceVideoOutIsFlipPending`,
  `sceVideoOutGetResolutionStatus`, and many others. `include/orbis/_types/video.h`
  defines `OrbisVideoOutBufferAttribute`, `OrbisVideoOutFlipStatus`,
  `OrbisVideoOutResolutionStatus`, `ORBIS_VIDEO_USER_MAIN 0xFF`,
  `ORBIS_VIDEO_OUT_BUS_MAIN 0`, `ORBIS_VIDEO_OUT_FLIP_VSYNC 1`,
  `ORBIS_VIDEO_OUT_FLIP_60HZ 0`,
  `ORBIS_VIDEO_OUT_PIXEL_FORMAT_A8B8G8R8_SRGB 0x80002200`,
  `ORBIS_VIDEO_OUT_TILING_MODE_LINEAR 1`.
- **AudioOut: real prototypes exist.** `include/orbis/AudioOut.h` declares
  `sceAudioOutInit`, `sceAudioOutOpen`, `sceAudioOutOutput`,
  `sceAudioOutOutputs`, `sceAudioOutSetVolume`, `sceAudioOutClose`,
  `sceAudioOutGetLastOutputTime`. `include/orbis/_types/audio_out.h` defines
  `ORBIS_AUDIO_OUT_PORT_TYPE_MAIN 0`, `ORBIS_AUDIO_OUT_PARAM_FORMAT_S16_STEREO 1`,
  plus mono/float variants.
- **AvPlayer: stubs only.** `include/orbis/AvPlayer.h` contains only
  `void sceAvPlayerXxx();` declarations with `// Empty Comment`; there are no
  struct definitions, no typedefs, and no return/argument types. Linking or
  calling it would require independently reverse-engineering the ABI.
- **Videodec / Videodec2 / VdecCore: stubs only.** `Videodec.h`,
  `Videodec2.h`, `VdecCore.h` likewise contain `void` stub declarations and
  comments only. `_types/sysmodule.h` defines module IDs
  `ORBIS_SYSMODULE_VIDEODEC = 0x008E` (commented libSceVideodec.sprx),
  `ORBIS_SYSMODULE_AV_PLAYER = 0x00A5`, `ORBIS_SYSMODULE_VIDEODEC2 = 0x00CF`,
  `ORBIS_SYSMODULE_VDECWRAP = 0x00D0`, `ORBIS_SYSMODULE_VDECSW = 0x00E5`,
  `ORBIS_SYSMODULE_VIDEO_DECODER_ARBITRATION = 0x00FC`, and internal
  `VDECCORE = 0x80000015`.
- **No GCM texture API.** The OpenOrbis `include/orbis` tree has
  `GnmDriver.h` among GNM headers, exposing low-level command-buffer/draw
  submission helpers (e.g. `sceGnmSubmitDone`, `sceGnmDrawIndex*`); there is no
  GCM header and no high-level GNM texture create/lock/upload API in the
  public tree. Any GCM/GNM texture streaming design would require extra
  reverse engineering and is not a public-API path.
- OpenOrbis samples contain no video playback sample (samples: SDL2, audio-wav,
  dialogs, exceptions, font, graphics, hello_world, input, keyboard,
  library_example, net_http, networking, piglet, pngdec, system, threading,
  trophies, using_library). The `graphics`/`piglet` samples are rendering-only.
- Build/load pitfall reported by ps4-cast (`docs/history.md`, v02.04):
  OpenOrbis ELFs do not fail the link on undefined symbols; check the ELF
  imports with `llvm-nm -u` for unexpected non-SCE/non-libc symbols.

## 4. Option analysis and evidence

### 4.1 FFmpeg software decode (chosen baseline)

Public evidence: `https://github.com/darkwitchblade/ps4-cast`, commit
`c2780c2494c8e4a6c33202940d69c38fb92b4a01` (README, `docs/history.md`,
`STEERING.md`, `portlibs/`, `app/src/`). Reference only; its code is not copied
into this repo. Key confirmed points from its checked-in docs/scripts:

- After an on-device `sceAvPlayer` failure (section 4.3), ps4-cast pivoted to
  FFmpeg software decode (history v02.00) and **confirmed video playback on
  device** ("ffmpeg SOFTWARE DECODE WORKS (video played)"). `STEERING.md`
  states software-remains the failure fallback for non-H.264 or when hardware
  open fails.
- Its FFmpeg port is a minimal static cross-build for OpenOrbis:
  `portlibs/build-ffmpeg.sh` and `build-ffmpeg-616.sh` target
  `x86_64-pc-freebsd12-elf` with clang/lld and OpenOrbis sysroot, build static
  libs, `--disable-everything --disable-network --disable-shared --enable-static`,
  enable only needed decoders/demuxers/parser/BSFs, and currently
  `--enable-asm --enable-x86asm --x86asmexe=nasm`. Current known-good is
  FFmpeg 6.1.6 with 6.1.1 kept as rollback (`portlibs/README-ffmpeg-staging.md`).
- Two libc shims were needed in `app/src/compat_ff.c`: weak symbols
  `sceLibcHeapExtendedAlloc=1` / `sceLibcHeapSize=0` for an unbounded heap, and
  `sysctl`/`sysctlbyname` stubs returning -1 (FFmpeg CPU-count probe). Network
  is disabled because OpenOrbis has no BSD sockets routed to the console net
  stack; our movie files are local so we do not need network protocols.
  Streaming/HLS support in ps4-cast is unrelated complexity we can omit.
- On-device performance envelope reported: 720p60 TS control reaches about
  60 FPS with no drops after presenter optimization; software-decoded HLS is
  capped at 720p/4 Mbps by policy; a 1920x960 software rendition decoded 24 fps
  but presented about 17 fps in earlier testing (`STEERING.md` v04.x entries).
  Its final v04.46 acceptance run was 1080p60 **hardware** (480 frames, five
  late drops). So 720p software is proven; 1080p+ software is not guaranteed.
- Another public PS4 homebrew media player, `Cpasjuste/pplay` (commit
  `039954636c1f2ef20b5ec188226e7ed245cbb763`), also uses FFmpeg libraries
  (`CMakeLists.txt`: `find_package(ffmpeg COMPONENTS avfilter avcodec avformat
  avutil swscale swresample)` with `PLATFORM_PS4` branches; mpv interface).
  We did not audit its decode internals, but it corroborates FFmpeg as an
  established PS4 homebrew media dependency.

Why original 1440p/1080p should not be decoded directly by v1 software path:
the originals are up to 2560x1440 Main@5.0 and 1080p High@4.2 with high
bitrates (up to 17.96 Mbps average). Host decode of movie 68 (1080p24, 40.54 s
video) took 6.37 s video-only (about 6.4x realtime) on the fast dev host;
decoding+scaling to 720p into a null sink took 5.08 s. That is a host upper
bound, not a PS4 measurement. Downscaling host-side cuts pixel count 4x for
1440p -> 720p and removes runtime scaling; the derived 720p pack is the
sensible baseline target.

### 4.2 `sceVideodec2` hardware H.264 decode (optional acceleration tier)

Public evidence: ps4-cast `app/src/vdec_hw.c`, `vdec_hw.h`, and STEERING/history:

- The module is loaded dynamically after elevated setup:
  `goldhen_enter()` (GoldHEN SDK jailbreak command in `goldhen.c`) -> module
  IDs `0x00CF` (`VIDEODEC2`) and `0x00D0` (`VDECWRAP`) -> `sceKernelLoadStartModule
  ("/system/common/lib/libSceVideodec2.sprx")` -> `sceKernelDlsym` for
  `sceVideodec2QueryDecoderMemoryInfo`, `QueryComputeMemoryInfo`,
  `AllocateComputeQueue`, `ReleaseComputeQueue`, `CreateDecoder`,
  `DeleteDecoder`, `Decode`, `Reset`. `goldhen_restore()` runs after open so
  decode itself is unprivileged. A syscall 594 `dynlib_load_prx` fallback
  exists if LoadStartModule fails. In short: **privileged module load is a
  hard prerequisite in the cited working implementation**.
- The ABI structs are hand-written reverse-engineered definitions (Vdec2Config,
  Vdec2MemInfo, Vdec2ComputeMemInfo, Vdec2ComputeConfig, Vdec2Input,
  Vdec2FrameBuffer, Vdec2Output). `resourceType=1`, `codecType=1` (H.264);
  defaults `maxFrameWidth=1920`, `maxFrameHeight=1088`, profile 100, maxLevel
  51, `maxDpbFrameCount=8`, `decodePipelineDepth=1`; compute queue and decoder
  memory allocated in direct memory (onion; GPU memory must be garlic);
  8 output frame buffers allocated on onion (`maxFrameBufferSize` from the
  driver, fallback 4 MiB). Output is NV12 (luma plane + interleaved UV at
  `pitch`).
- Input is Annex B H.264 access units: FFmpeg's `h264_mp4toannexb` bitstream
  filter converts MP4 samples, with a 4 MiB per-AU sanity guard. PTS/DTS are
  tracked through a small FIFO because a decoder can delay/reorder output.
  `sceVideodec2Decode` is synchronous and must not be abandoned/aborted if it
  hangs; it runs on a caller thread with an **8 MiB stack** (header note: the
  decoder uses ~31 KiB stack frames and overflows a default pthread stack).
  Teardown must fence GPU compute with `sceGnmSubmitDone()` and pause between
  delete/release/free steps; freeing direct memory while the GPU is writing
  can hang the GPU.
- Reported risks and measured outcomes: an intermittent compositor-side
  `CE-36329-3` system fault was associated with `sceVideodec2` open/close churn;
  mitigations are GPU fences, quiesce delays (250 ms before open, 20 ms between
  teardown steps), no rapid open/close, and fail-closed app exit on a decode
  hang (process watchdog via `vdec_hw_inflight_us`). On-device direct-memory
  telemetry showed about 35,952 KiB per 1080p MP4 hardware session and no leak
  across four cast cycles (`STEERING.md` v03.00). Final acceptance (v04.46):
  1080p60 hardware run of 480 frames with five late drops, no queue/reorder
  drops, no crash. v04.43 added a 4-frame visual-order floor when PTS != DTS
  and regressed-PTS rejection.
- Limits for our port: only the 1080p (max 1920x1088) envelope is publicly
  proven; opening 2560x1440 would need untested driver memory/frame sizes.
  That is another reason the derived pack should cap at 720p (or 1080p if we
  choose to test it). Module loading depends on GoldHEN/firmware capabilities
  and private ABI stability; a failure must transparently fall back to software.

### 4.3 `sceAvPlayer` (rejected)

- OpenOrbis `AvPlayer.h` is empty void stubs; no ABI is provided.
- ps4-cast's on-device log (history v0.4 through v02.00, GoldHEN 11.00) shows:
  64-bit pointer handles had to be inferred (shadPS4/Force67 references), the
  bundled `/app0` reader did not work until custom file callbacks were added,
  and after fixing ABI issues AvPlayer initialized with rc=0 but produced a
  STOP event with **0 frames** for both local and HTTP sources. Their stated
  conclusion: AvPlayer's hardware decoder needs an entitlement the
  unprivileged homebrew profile does not grant, and the privileged profile they
  tried would not boot. That is one project's environment, not a proof for all
  firmwares, but it is the opposite of a safe foundation. We should not build
  on `sceAvPlayer` without a dedicated on-device proof on our target console.

### 4.4 Pre-transcoded frames (fallback only)

- Uncompressed raw NV12 for all 85 originals = 35,825,371,200 bytes (33.36 GiB);
  at 720p for all 8,811 frames = 12,180,326,400 bytes (11.34 GiB). Not viable
  as a pack.
- JPEG frame sequence, measured on the host with FFmpeg 9.0.2 (`-q:v 5`,
  scaled to 720p): movie 0 (1320x600 source, 26 frames) = 2,280,349 bytes
  (87,706 B/frame average, larger than the 1.27 MB MP4); movie 68 first 24
  frames at 720p = 529,061 bytes (22,044 B/frame; extrapolated ~21.4 MB for
  973 frames); movie 68 first 24 frames at 1080p = 883,806 bytes
  (36,825 B/frame). Frame size varies hugely with motion/detail (22-88 KB per
  720p frame in these samples), so a full 85-movie frame pack would be roughly
  190-775 MiB plus 65.01 MiB of PCM S16 stereo 48 kHz audio (68,165,664 bytes) -
  larger and with 8,811 file/seek operations compared with the 105.27 MiB
  derived H.264 pack.
- Good uses: a tiny guaranteed fallback for a handful of critical clips
  (startup logo, error/transition movie) or an emergency path if the FFmpeg
  library fails to build/run. Also useful for golden-frame color/presenter
  tests on device (load known JPEG/raw frames into VideoOut without needing
  the decoder).

## 5. Recommended architecture in detail

### 5.1 Host derived asset pipeline

1. **Carve**: `tools/ps4/movie_extract.py` scans the `.pak` for `ftypmp42`,
   validates and walks top-level MP4 boxes to each file's true end, writes
   85 files to a build directory, and verifies count/total bytes/manifest
   digest (`b45801b9...febcad`). It must accept moov-at-end (index 51) and skip
   the false `ftyp` at 78,677,072.
2. **Transcode** (reproducible FFmpeg invocation):
   `-vf scale=1280:720:force_original_aspect_ratio=decrease:force_divisible_by=2,pad=1280:720:(ow-iw)/2:(oh-ih)/2:black`
   (all movies are 16:9 except index 0 at 2.2:1, which gets pillarboxed),
   `-c:v libx264 -preset fast -crf 23 -profile:v high -level 4.0 -pix_fmt yuv420p -g 48 -bf 0 -movflags +faststart`,
   audio `-c:a aac -b:a 128k -ar 48000 -ac 2` (or `-an` for index 51).
   The measured 105.27 MiB pack used `-preset fast -crf 23` and default
   B-frames (3) with `scale=-2:720`; adding `-bf 0` and pad changes the size
   slightly (re-measure and record in the derived manifest; budget ~110-120
   MiB). Keep an output manifest (`movies.json`: index, derived sha256, bytes,
   duration, 1280x720, fps, has_audio, keyframes).
3. **Package**: include derived movies in the PS4 app package data (or a
   separate downloadable asset pack) under a stable path such as
   `/app0/movies/movie_XX.mp4`; never commit them to git. Originals remain in
   `C:\dgps4-cache\original`.
4. **Host validation**: decode every derived file (`ffmpeg -v error -xerror -i
   f -f null -`), assert `moov` before `mdat`, 1280x720 H.264/AAC, frame count
   and duration within one frame of source, and record pack SHA-256.

### 5.2 Decode and conversion

- API: `avformat_open_input`/`avformat_find_stream_info` on local file (or
  custom AVIO from `sceKernelRead`); `avcodec_find_decoder(H264)`,
  `avcodec_find_decoder(AAC)`; single video decode thread + audio decode/ring
  thread (or one decode thread feeding both queues, as ps4-cast does), with
  an 8 MiB pthread stack for safety (ps4-cast uses 8 MiB for all decode
  threads because FFmpeg/Orbis stack use can be large and hardware decode
  requires it).
- Pixel target: FFmpeg outputs `AV_PIX_FMT_YUV420P` (software) or NV12
  (hardware). Presenter converts to 32-bit linear BGRA word
  `0x80000000 | (r << 16) | (g << 8) | b` per pixel (matching ps4-cast's
  format `0x80000000`); use integer fixed-point BT.709 limited->full RGB
  (precomputed horizontal maps/YUV contribution tables like ps4-cast v04.40 to
  avoid per-pixel divides) or libswscale with explicit BT.709 matrix. Verify
  exact color/range with a test pattern on device; OpenOrbis also documents
  `ORBIS_VIDEO_OUT_PIXEL_FORMAT_A8B8G8R8_SRGB 0x80002200`, so the final format
  constant should be confirmed by a color-bar test.
- Optimize conversion: convert/scale at 720p (3,686,400 bytes RGB/frame) or
  have the display scan out a 1280x720 linear buffer and let VideoOut upscale
  to 1080p output (ps4-cast's STEERING lists a "HW-scaled framebuffer" as a
  future idea; it is **not verified** by that project, treat as a device test).
  Keep a letterbox black background for non-16:9 movies.

### 5.3 Frame upload / presentation path (proven API sequence)

This is the sequence ps4-cast uses on-device in `app/src/gfx.c`; it maps
directly to OpenOrbis prototypes:

1. `sceVideoOutOpen(ORBIS_VIDEO_USER_MAIN (0xFF), ORBIS_VIDEO_OUT_BUS_MAIN (0),
   0, 0)`.
2. Allocate 3 frame buffers in direct memory (2 MiB alignment; ps4-cast uses
   `sceKernelAllocateDirectMemory(..., type 3 /*garlic*/, ...)` +
   `sceKernelMapDirectMemory`). Sizes: 720p 3 x 3,686,400 = 11,059,200 bytes
   (10.55 MiB); 1080p 3 x 8,294,400 = 24,883,200 bytes (23.73 MiB); 1440p
   would be 42.19 MiB (avoid).
3. `sceVideoOutSetBufferAttribute(attr, 0x80000000, 1 /*linear tiling*/,
   0 /*16:9*/, width, height, width)` then `sceVideoOutRegisterBuffers(video,
   0, buffers, 3, attr)`; `sceVideoOutSetFlipRate(video, 0)` (60 Hz).
4. Each frame: wait until the target buffer is no longer being scanned
   (ps4-cast waits for a flip newer than that buffer's previous flip via
   `sceVideoOutGetFlipStatus`; its flipArg check also bounds flip queue to
   <= 2 pending). Convert the decoded frame into the target buffer.
5. `sceVideoOutSubmitFlip(video, idx, ORBIS_VIDEO_OUT_FLIP_VSYNC, frameID)`;
   immediately call `sceGnmSubmitDone()` (ps4-cast comments that this gives
   the system a clean suspend boundary, avoiding
   `CPU_FAULT_SUBMITDONE_TIMEOUT_IN_SUSPEND`). Check return codes; on negative
   submit or flip-stall (>3 s), fail closed (log + release display resources +
   exit) rather than leaving an unkillable VideoOut context.
6. Hold the last frame by re-flipping it on pause/end; clear/redraw bars
   explicitly when geometry changes (ps4-cast v04.44 fix for stale letterbox
   pixels). On normal stop, stop flips, unregister buffers, close VideoOut,
   release direct memory; keep teardown idempotent.

Why not compositing through the game renderer? Fullscreen FMV layers are the
common case here (logo, cutscenes, endings). The game engine integration may
instead want the video as a scene texture (UE5 `MediaTexture` usage). In that
case the renderer must provide a dynamic texture upload path; OpenOrbis has no
public GNM texture API, so this must be evaluated against whichever renderer
group C selects (e.g. Vulkan/vkd3d or OpenGNM). v1 should use the dedicated
VideoOut layer; adding in-world video textures is a later optional feature.

### 5.4 Audio output and A/V sync

Source is already AAC-LC 48 kHz stereo; libswresample converts decoded planar
float to S16 interleaved stereo at 48 kHz (no rate conversion needed, but keep
swresample for generality). Output uses OpenOrbis `sceAudioOut`:

- `sceAudioOutInit()`; one persistent `sceAudioOutOpen(0xFF /*system user*/,
  ORBIS_AUDIO_OUT_PORT_TYPE_MAIN (0), 0, 256 /*grain*/, 48000,
  ORBIS_AUDIO_OUT_PARAM_FORMAT_S16_STEREO (1))`; set all channels to 0 dB
  (`sceAudioOutSetVolume(handle, 0xFFF, vol[8]={32768,...})`) because default
  volume can be silent. Reuse the open port across movies; rapid open/close
  exhausted ports in ps4-cast testing.
- Output thread pulls 256-frame grains (5.33 ms) from an interleaved int16
  ring buffer; `sceAudioOutOutput(handle, grain)` blocks about 5.33 ms and
  therefore paces output in real time. Ring depth 8 s (~1.5 MiB) absorbs
  decoder bursts; local files can use less, but the proven size is cheap.
- **Master clock**: audio device timeline, `clock_sec = base + hw_frames /
  48000`, with `base = first_audio_pts - hw_frames/48000` anchored on the first
  decoded audio PTS. The device timeline advances in real time even during
  underrun (silence padded grains); padding debt is capped (500 ms) and repaid
  gradually at 16 frames/grain (~6% pull-back) so video resyncs smoothly and a
  long starvation cannot cause a multi-second clock drag. On pause, stop
  advancing the clock and output silence; on seek/flush, clear ring, reset
  clock/base/debt, re-anchor. Do not use "decoded content frames" as the clock
  (ps4-cast v03.61 deadlocked when video queue backpressure stopped audio
  decode; device time avoids that).
- **Startup**: prefill ~500 ms of decoded audio (ps4-cast uses 500 ms non-HLS,
  1000 ms HLS) and one ready video frame before releasing the clock; timeout
  5 s for odd streams. Video present loop picks the newest frame with
  `pts_us <= clock_us`, drops older due frames, presents the first frame
  immediately, and holds the last frame at EOF. If audio is absent (index 51)
  or `audio_open` fails, use `clock_us = (now - start_proc) + start_pts` from
  `sceKernelGetProcessTime` (ps4-cast fallback path). A small manual A/V trim
  constant (`av_sync_ms`) is useful for device calibration; `sceAudioOutGetLastOutputTime`
  is available in OpenOrbis if finer latency reporting is wanted later.
- Frame pacing: 30 fps content repeats each frame for 2 vblanks; 24 fps content
  displays on a 2/3 cadence; drop frames only when behind clock by more than a
  frame and keep audio continuous. No speed change/resampling is needed.

### 5.5 Player state machine and game integration

Expose a small C API to the game:
`movie_play(id, flags /*loop, skippable, hold_last, fade*/)` and
`movie_stop()`, `movie_poll()` (returns state / progress), plus optional
`movie_last_frame()` for hold/fade. States: IDLE -> OPENING -> BUFFERING ->
PLAYING -> (PAUSED) -> DRAINING -> DONE/FAILED. The game loop calls
`movie_update()`/presenter; on `DONE` control returns to the engine. For
skippable cutscenes, stop audio output, flush queues, decoder reset/close, and
return. On failure (missing file, decode error, VideoOut fault) raise an error
state; gameplay should be able to continue with a static fallback card (using
textures already available) rather than deadlock the story flow. Looping for
`MP_Logo_Video`-style use is a flags option; endings may play a sequence
(68/69/70 are the three 40.576 s ending movies; exact trigger mapping is a
later integration task).

## 6. Build plan and implementation phases

1. **Phase 0 (c09, this task)**: inventory + design doc + host measurements.
2. **Phase 1 host tooling (no PS4 needed)**:
   - `tools/ps4/movie_extract.py` carver + manifest verification;
   - `tools/ps4/prepare_movies.py` 720p derived pack transcode + manifest;
   - CI check script: 85/85 decode, derived pack properties, pack size/hash.
   Acceptance: reproducible pack from original cache; no media committed.
3. **Phase 2 host-testable player core**:
   - Clean-room C11/C++ module with interfaces for file input, video decoder,
     audio decoder, clock/sink, presenter; FFmpeg backend guarded so host
     builds link system FFmpeg and PS4 builds link static libs;
   - PTS scheduler, audio-master clock with fallback, seek/flush, EOF/hold,
     error handling; deterministic unit tests with virtual clock and fake
     sinks (section 8).
4. **Phase 3 PS4 integration**:
   - Cross-build FFmpeg 6.1.x static libs with OpenOrbis toolchain following
     the minimal configure recipe (h264/aac/mov/swscale/swresample, no
     network; compat `sysctl` + heap symbol shim); verify ELF imports with
     `llvm-nm -u`;
   - Implement `sceVideoOut` presenter (720p/1080p linear triple buffer, flip
     status fence, `sceGnmSubmitDone`, fail-closed teardown) and `sceAudioOut`
     output thread;
   - Load movies from package `/app0` via `sceKernelOpen`/`sceKernelRead` or
     custom AVIO;
   - Device smoke test: color bars -> movie 0, 2, 51, 68 -> 85-movie soak.
5. **Phase 4 game/engine hookup**:
   - Map movie indices to UE5 media assets/triggers (needs uasset parsing;
     coordinate with asset/engine tasks);
   - Wire logo/comic/runskill/ending state transitions, skip and fallback
     behavior, package data path, memory budget with rest of game.
6. **Phase 5 optional acceleration and polish**:
   - If target console setup supports GoldHEN privileged module load, add
     `sceVideodec2` backend behind runtime probe + settings flag; cap at
     720p/1080p; verify 1080p24/30 playback, seek/reset, teardown fences,
     long open/close soak; keep software fallback always available.
   - Test 720p VideoOut buffer scanout upscaling vs 1080p output; evaluate
     in-world video texture only if the chosen renderer exposes a safe upload.

## 7. Performance, storage, and risk analysis

### 7.1 Derived pack and memory numbers (measured)

- Source set: 461.59 MiB, 85 files, 356.78 s, 8,811 video frames.
- Host transcode test (`-preset fast -crf 23`, scale to 720p, AAC 128k,
  faststart): **85/85 succeeded**, output total **110,387,179 bytes =
  105.27 MiB** (22.8% of source), 184.63 s total on the host; slowest file
  movie 70 (25.49 s) and movie 68 (19.84 MB, 24.54 s). All 85 derived files
  decoded cleanly (`-v error -xerror`, 13.32 s). Host timings are dev-machine
  figures only, not PS4 predictions.
- Frame math:
  - 720p: NV12 1,382,400 B/frame, BGRA 3,686,400 B/frame; 3-buffer RGB =
    11,059,200 B (10.55 MiB). At 24 fps, RGB write = 88.5 MB/s; at 30 fps =
    110.6 MB/s.
  - 1080p: NV12 3,110,400 B/frame, BGRA 8,294,400 B/frame; triple =
    23.73 MiB; RGB write 199.1 MB/s at 24 fps, 248.8 MB/s at 30 fps.
  - 1440p: NV12 5,529,600 B/frame, BGRA 14,745,600 B/frame; triple = 42.19
    MiB; RGB write 353.9 MB/s at 24 fps - clearly the wrong thing to do on CPU.
- Software path memory estimate: 720p triple VideoOut buffers 10.55 MiB +
  8-12 queued decoded frames (~11-17 MiB) + FFmpeg heap/contexts + 8 s audio
  ring (1.5 MiB) + 8 MiB decode stack -> well under 100 MiB. Derived files are
  read from storage on demand (~110 MiB total pack).
- Hardware path memory (from ps4-cast, not measured by us): ~35,952 KiB direct
  memory per 1080p MP4 session plus 8 MiB stack; 8 frame buffers of driver
  `maxFrameBufferSize` on onion (at 1080p NV12 3.11 MB each -> at least ~24.9
  MB in the pool if 8 are rotated); 1440p would be ~44.2 MB pool plus decoder
  memory and is untested.

### 7.2 Why not JPEG/raw fallback for everything

Raw NV12 at source resolution: 33.36 GiB; at 720p: 11.34 GiB. JPEG q5 720p is
data-dependent (22-88 KB/frame in samples), estimated 190-775 MiB for 8,811
frames plus 65.01 MiB PCM audio, with 8,811 image opens/color converts. The
derived 720p H.264 pack is 105.27 MiB and needs no per-frame file I/O. Keep
JPEG/raw only as a small emergency or test path.

### 7.3 Risk register and mitigations

| Risk | Evidence / likelihood | Mitigation |
|---|---|---|
| FFmpeg cross-build/toolchain friction | ps4-cast needed target `x86_64-pc-freebsd12-elf`, compat `sysctl`, heap symbols, specific configure flags | Pin FFmpeg 6.1.x and exact configure; static libs; CI cross-build; follow public recipe; keep 6.1.1 rollback |
| SW decode too slow at 1080p/1440p | ps4-cast SW policy caps 720p; 1920x960 SW rendered ~17 fps in earlier tests | Ship 720p derived pack; avoid runtime scaling; profile on device; optional HW tier |
| VideoOut lifetime/faults | ps4-cast reports unkillable display context if exiting with queued flips; flip errors/stalls | Triple buffer; wait on newer flip; `sceGnmSubmitDone` each frame; fail-closed + release display resources; never reuse scanned surface |
| Audio device issues | ps4-cast: default volume can be 0; system user required; rapid open/close exhausts ports; content-based clock deadlocks | Keep one port open; set 0 dB volumes; use device timeline clock; pause freezes clock; flush/re-anchor on seek |
| `sceVideodec2` privilege/ABI instability | Requires GoldHEN jailbreak elevation; reverse-engineered structs; CE-36329-3 churn bugs; synchronous unbortable decode | Optional tier only, runtime probe, SW fallback, 1080p cap, 8 MiB stack, fences/quiesce, no rapid reopen, watchdog fail-close |
| `sceAvPlayer` unavailable | OpenOrbis stubs; ps4-cast 0 frames due to entitlement | Do not depend on it; optional future experiment only with on-device proof |
| Color mismatch | Source streams report BT.709 limited (sampled clips); ps4-cast uses `0x80000000` packing while OpenOrbis lists `0x80002200` | Color-bar test on device; explicit BT.709 limited->full conversion; record chosen pixel format constant |
| 720p VideoOut scanout upscale unverified | ps4-cast STEERING suggests it but does not claim it tested | Test on device; fall back to converting at 1080p canvas if not supported |
| Index 51 special case | video-only, moov after mdat, 1.75 s | Parser accepts moov at end; scheduler uses process clock when no audio; test explicitly |
| UE asset/trigger mapping missing | utoc gives asset names but not movie index mapping | Phase 4 task parses data assets/media sources; until then drive by extraction index manifest |

## 8. Host-side test plan (concrete)

1. **Carver/inventory test** (host, already exercised in this task):
   run carver on original `.pak` -> assert 85 files, total 484,012,981 bytes,
   per-file manifest digest `b45801b9...febcad`; assert index 51 top-level
   boxes are `ftyp,uuid,mdat,moov` and no audio stream; reject false `ftyp`.
2. **Full source validation** (host): `ffmpeg -v error -i movie.mp4 -f null -`
   for all 85 -> rc 0, empty stderr (already measured: 85/85, 39.12 s);
   `ffmpeg -hide_banner -i` stream probe matches section 2.2 (68 Main + 17
   High H.264 yuv420p; 84 AAC LC 48k stereo; movie 51 no audio).
3. **Derived pack validation** (host, already exercised): transcode all 85
   with the production script; assert 85/85 decode (`-xerror`), 1280x720
   output, 48 kHz stereo AAC or none, `moov` before `mdat`, no B-frames
   (`ctts` absent), frame count/duration within 1 frame of source, total size
   recorded in manifest (baseline measured 105.27 MiB).
4. **Player-core unit tests** (host, fake clock/audio/video sinks):
   - 24 fps and 30 fps schedules over a 60 Hz virtual present ticker: frame
     selection, 2/3 cadence, zero late drops when clock tracks realtime;
   - audio clock math: anchor, 5.33 ms grains, underrun padding debt cap
     (500 ms), gradual repayment, pause/resume freeze, seek/flush re-anchor;
   - video-only fallback clock (movie 51, 1.75 s, 42 frames);
   - reorder cases: a clip with B-frames (e.g. source index 0 or a derived
     clip encoded with B-frames for the test), PTS FIFO, regressed-PTS reject;
   - stop/seek/EOF transitions: ring flush, decoder flush/reset, resources
     released; 100+ sequential open/play/close cycles without handle growth;
   - malformed inputs (truncated file, missing moov, zero-byte, bad box size)
     return FAILED without crash or hang;
   - color conversion golden test: BT.709 limited test pattern -> BGRA equals
     reference swscale output (or expected bars/RGB values) on sample frames;
   - full derived-set playback simulation: 85 movies, 8,811 frames, expected
     frame counts and durations; audio streams length matches except movie 51.
5. **Device smoke/soak tests** (later PS4 task, requires console or CI device):
   - VideoOut color bars via direct frame upload (validates format constant,
     orientation, color range, triple buffer flip timing);
   - play movie 0 (1320x600/pillarbox), movie 2 (1080p/30), movie 68 (long
     1080p/24 ending), movie 1 (1440p source in -> 720p derived), movie 51
     (video-only); capture presented fps, drops, flip wait, audio underruns,
     A/V offset;
   - 85-movie sequential soak and repeated open/close cycles; verify no
     direct-memory/handle leak and clean suspend/close behavior;
   - optional `sceVideodec2` tier: capability probe, 1080p24/30 decode test,
     seek/reset, 10+ open/close cycles with dmem telemetry and fail-closed
     hang detection; otherwise SW fallback must remain bit-for-bit functional.

## 9. Open questions / hypotheses (clearly not confirmed)

- Exact mapping of movie indices 0..84 to game assets/triggers (`MP_Logo_Video`,
  `MP_Comic_Movie`, `MP_MainGame_Runskill_Video`, `DA_ComicMovie_*`,
  `T_ENDING_*`/endings 68-70) - hypothesis only from name hints; requires
  uasset parsing in a follow-up task.
- On-device smoothness of 720p software decode of our 30 fps and 24 fps clips
  on the target PS4 model/firmware - predicted feasible from ps4-cast's 720p
  software results, but must be measured.
- Whether 720p linear `sceVideoOut` buffers can be scanned out scaled to 1080p
  display without extra CPU conversion - noted as an unimplemented idea in
  ps4-cast STEERING, needs device test.
- Exact VideoOut pixel-format constant (`0x80000000` as used by ps4-cast vs
  OpenOrbis `0x80002200`) and whether VRAM/garlic layout works identically on
  our target - test with color bars.
- `sceVideodec2` behavior on our target firmware/GoldHEN version - only
  third-party evidence from GoldHEN 11.00 cited; not verified here.
- Whether `sceAvPlayer` can work under any homebrew profile on our target -
  no evidence; currently treated as unavailable.

## 10. References

- OpenOrbis toolchain headers: `https://github.com/OpenOrbis/OpenOrbis`,
  commit `0a1aaf9dd4a92695538bdeb09fb056d06dd11725`:
  `include/orbis/VideoOut.h`, `_types/video.h`, `AudioOut.h`,
  `_types/audio_out.h`, `AvPlayer.h`, `Videodec.h`, `Videodec2.h`,
  `VdecCore.h`, `_types/sysmodule.h`, `GnmDriver.h`; sample list under
  `samples/`.
- ps4-cast engineering evidence: `https://github.com/darkwitchblade/ps4-cast`,
  commit `c2780c2494c8e4a6c33202940d69c38fb92b4a01`:
  `README.md`, `STEERING.md`, `docs/history.md`, `portlibs/build-ffmpeg.sh`,
  `portlibs/build-ffmpeg-616.sh`, `portlibs/README-ffmpeg-staging.md`,
  `app/src/vdec_hw.c`, `app/src/vdec_hw.h`, `app/src/gfx.c`,
  `app/src/audio.c`, `app/src/player_ff.c`, `app/src/compat_ff.c`,
  `app/src/goldhen.c`.
- pPlay (secondary FFmpeg precedent): `https://github.com/Cpasjuste/pplay`,
  commit `039954636c1f2ef20b5ec188226e7ed245cbb763`: `CMakeLists.txt`,
  `README.MD`.
- Original Windows build in `C:\dgps4-cache\original`: executable strings,
  `.utoc` package names, `.pak` embedded MP4s (not committed).
- Host tooling measurements: FFmpeg 9.0.2-essentials (imageio-ffmpeg
  `ffmpeg-win-x86_64-v9.0.2.exe`), temporary scripts under the agent temp
  directory (not committed).

## Appendix A - full 85-movie inventory (extraction index order)

Carved MP4s from `PUKEY_GODDESS_SHOT_TRICK-Windows.pak`. `profile@level` is
the H.264 `avcC` profile_idc/level_idc (77=Main, 100=High; 31=3.1, 42=4.2,
50=5.0). `keyf` is the stss sync-sample count. `layout`: fast = moov before
mdat, end = moov after mdat. `sha256` is the first 12 hex chars of the carved
file hash; full hashes are reproducible with the carver.

| idx | bytes | dur (s) | video | profile@level | fps | frames | keyf | ctts | layout | audio | sha256[0:12] |
|---:|---:|---:|---|---|---:|---:|---:|---:|---|---|---|
| 0 | 1265876 | 1.109 | 1320x600 | Main@3.1 | 24 | 26 | 2 | 14 | fast | AAC | `6a3a400293ab` |
| 1 | 2474057 | 2.368 | 2560x1440 | Main@5.0 | 24 | 56 | 2 | - | fast | AAC | `f2a1a415c49a` |
| 2 | 6482153 | 3.989 | 1920x1080 | High@4.2 | 30 | 119 | 4 | - | fast | AAC | `748f7bb746c9` |
| 3 | 3223201 | 3.029 | 1920x1080 | High@4.2 | 30 | 90 | 3 | - | fast | AAC | `a5c596a9afea` |
| 4 | 21125210 | 10.069 | 1920x1080 | High@4.2 | 30 | 301 | 11 | - | fast | AAC | `1340b9d7fbf1` |
| 5 | 4305618 | 2.368 | 1920x1080 | High@4.2 | 30 | 70 | 3 | - | fast | AAC | `c53ab00dba65` |
| 6 | 4628199 | 2.368 | 1920x1080 | High@4.2 | 30 | 70 | 3 | - | fast | AAC | `49c3fc0f3519` |
| 7 | 3344485 | 3.797 | 1920x1080 | High@4.2 | 30 | 113 | 4 | - | fast | AAC | `779cd44b41ca` |
| 8 | 8685704 | 4.672 | 1920x1080 | High@4.2 | 30 | 139 | 5 | - | fast | AAC | `05781f159ea2` |
| 9 | 15337586 | 9.024 | 1920x1080 | High@4.2 | 30 | 270 | 9 | - | fast | AAC | `8733676c27c2` |
| 10 | 6974345 | 6.037 | 1920x1080 | High@4.2 | 24 | 144 | 6 | - | fast | AAC | `ca2b81125e81` |
| 11 | 11856031 | 10.069 | 1920x1080 | High@4.2 | 24 | 241 | 11 | - | fast | AAC | `beb0d990c87c` |
| 12 | 11255570 | 10.069 | 1920x1080 | High@4.2 | 24 | 241 | 11 | - | fast | AAC | `cb4b068a8b88` |
| 13 | 13557218 | 6.037 | 1920x1080 | High@4.2 | 24 | 144 | 1 | - | fast | AAC | `0325a1b54d84` |
| 14 | 1173679 | 2.027 | 2560x1440 | Main@5.0 | 24 | 48 | 2 | - | fast | AAC | `c77b64ebd815` |
| 15 | 1159096 | 2.027 | 2560x1440 | Main@5.0 | 24 | 48 | 2 | - | fast | AAC | `712aa5a0bb42` |
| 16 | 1171285 | 2.027 | 2560x1440 | Main@5.0 | 24 | 48 | 2 | - | fast | AAC | `5fb7627a7a7e` |
| 17 | 1177780 | 2.027 | 2560x1440 | Main@5.0 | 24 | 48 | 2 | - | fast | AAC | `a206a26248ac` |
| 18 | 1163532 | 2.027 | 2560x1440 | Main@5.0 | 24 | 48 | 2 | - | fast | AAC | `3db242294c66` |
| 19 | 1154477 | 2.027 | 2560x1440 | Main@5.0 | 24 | 48 | 2 | - | fast | AAC | `6382c2179cab` |
| 20 | 1175997 | 2.027 | 2560x1440 | Main@5.0 | 24 | 48 | 2 | - | fast | AAC | `16807239bcba` |
| 21 | 1153131 | 2.027 | 2560x1440 | Main@5.0 | 24 | 48 | 2 | - | fast | AAC | `feb3d96ce6bc` |
| 22 | 1172375 | 2.027 | 2560x1440 | Main@5.0 | 24 | 48 | 2 | - | fast | AAC | `3a52f824a116` |
| 23 | 1163172 | 2.027 | 2560x1440 | Main@5.0 | 24 | 48 | 2 | - | fast | AAC | `8adf64d37391` |
| 24 | 1173026 | 2.027 | 2560x1440 | Main@5.0 | 24 | 48 | 2 | - | fast | AAC | `af1cb7cafd47` |
| 25 | 1159482 | 2.027 | 2560x1440 | Main@5.0 | 24 | 48 | 2 | - | fast | AAC | `1a526e63742e` |
| 26 | 1164650 | 2.027 | 2560x1440 | Main@5.0 | 24 | 48 | 2 | - | fast | AAC | `32c6b798b5d3` |
| 27 | 1165009 | 2.027 | 2560x1440 | Main@5.0 | 24 | 48 | 2 | - | fast | AAC | `6847ded76f0e` |
| 28 | 1153097 | 2.027 | 2560x1440 | Main@5.0 | 24 | 48 | 2 | - | fast | AAC | `b158f87f2012` |
| 29 | 119088 | 0.107 | 2560x1440 | Main@5.0 | 24.01 | 2 | 1 | - | fast | AAC | `17b30a96ab8f` |
| 30 | 1224923 | 2.027 | 2560x1440 | Main@5.0 | 24 | 48 | 2 | - | fast | AAC | `6e6e557340fd` |
| 31 | 1337362 | 1.451 | 2560x1440 | Main@5.0 | 24 | 34 | 2 | - | fast | AAC | `42b292570dba` |
| 32 | 872272 | 1.024 | 2560x1440 | Main@5.0 | 24 | 24 | 1 | - | fast | AAC | `a88c02d55c54` |
| 33 | 167588 | 0.277 | 2560x1440 | Main@5.0 | 24 | 6 | 1 | - | fast | AAC | `2a28e738437e` |
| 34 | 1694745 | 1.323 | 2560x1440 | Main@5.0 | 24 | 31 | 2 | - | fast | AAC | `8569671be825` |
| 35 | 736539 | 1.323 | 2560x1440 | Main@5.0 | 24 | 31 | 2 | - | fast | AAC | `39408cbabea6` |
| 36 | 2168780 | 3.456 | 2560x1440 | Main@5.0 | 24 | 82 | 3 | - | fast | AAC | `744596e0f823` |
| 37 | 1745972 | 2.901 | 2560x1440 | Main@5.0 | 24 | 69 | 3 | - | fast | AAC | `59ea48dd7ed1` |
| 38 | 1665921 | 3.328 | 2560x1440 | Main@5.0 | 24 | 79 | 3 | - | fast | AAC | `8774ff1e4040` |
| 39 | 3004057 | 3.605 | 2560x1440 | Main@5.0 | 24 | 86 | 3 | - | fast | AAC | `0e2d0940d804` |
| 40 | 2141252 | 3.541 | 2560x1440 | Main@5.0 | 24 | 84 | 3 | - | fast | AAC | `d7405d8f0106` |
| 41 | 4298431 | 4.373 | 2560x1440 | Main@5.0 | 24 | 104 | 4 | - | fast | AAC | `6771c1e090c5` |
| 42 | 1632619 | 2.667 | 2560x1440 | Main@5.0 | 24 | 63 | 3 | - | fast | AAC | `eb7adb8881b8` |
| 43 | 3339472 | 2.944 | 2560x1440 | Main@5.0 | 24 | 70 | 3 | - | fast | AAC | `70384216a55a` |
| 44 | 801813 | 1.024 | 2560x1440 | Main@5.0 | 24 | 24 | 1 | - | fast | AAC | `3c9dba5e4e86` |
| 45 | 5667964 | 4.992 | 2560x1440 | Main@5.0 | 24 | 119 | 4 | - | fast | AAC | `3a70791d9f99` |
| 46 | 1397664 | 1.024 | 2560x1440 | Main@5.0 | 24 | 24 | 1 | - | fast | AAC | `513c5bed0178` |
| 47 | 6652345 | 5.525 | 2560x1440 | Main@5.0 | 24 | 132 | 5 | - | fast | AAC | `6afe502c1bd6` |
| 48 | 657395 | 0.576 | 2560x1440 | Main@5.0 | 24 | 13 | 1 | - | fast | AAC | `5a88cc69cd87` |
| 49 | 662842 | 0.576 | 2560x1440 | Main@5.0 | 24 | 13 | 1 | - | fast | AAC | `41645e1d015a` |
| 50 | 1248177 | 0.981 | 2560x1440 | Main@5.0 | 24 | 23 | 1 | - | fast | AAC | `095e44872a29` |
| 51 | 653707 | 1.750 | 1920x1080 | Main@4.2 | 24 | 42 | 2 | - | end | none | `0e528c17f39f` |
| 52 | 386738 | 0.981 | 2560x1440 | Main@5.0 | 24 | 23 | 1 | - | fast | AAC | `4dbe4eb3af2c` |
| 53 | 969718 | 1.024 | 2560x1440 | Main@5.0 | 24 | 24 | 1 | - | fast | AAC | `44ea0ca393b4` |
| 54 | 616555 | 0.533 | 2560x1440 | Main@5.0 | 24 | 12 | 1 | - | fast | AAC | `a1ed7ff21648` |
| 55 | 181107 | 0.277 | 2560x1440 | Main@5.0 | 24 | 6 | 1 | - | fast | AAC | `3d593767e357` |
| 56 | 240028 | 0.277 | 2560x1440 | Main@5.0 | 24 | 6 | 1 | - | fast | AAC | `1ab84de1f6a5` |
| 57 | 1458898 | 1.984 | 2560x1440 | Main@5.0 | 24 | 47 | 2 | - | fast | AAC | `5231e9d746a7` |
| 58 | 283240 | 1.024 | 2560x1440 | Main@5.0 | 24 | 24 | 1 | - | fast | AAC | `b03ad888834b` |
| 59 | 226454 | 0.832 | 2560x1440 | Main@5.0 | 24 | 19 | 1 | - | fast | AAC | `afbd447ee9a3` |
| 60 | 445146 | 1.024 | 2560x1440 | Main@5.0 | 24 | 24 | 1 | - | fast | AAC | `b57ec5a20166` |
| 61 | 709064 | 0.619 | 2560x1440 | Main@5.0 | 24 | 14 | 1 | - | fast | AAC | `d524beb303cc` |
| 62 | 703331 | 0.619 | 2560x1440 | Main@5.0 | 24 | 14 | 1 | - | fast | AAC | `ac0b8899b035` |
| 63 | 724570 | 0.619 | 2560x1440 | Main@5.0 | 24 | 14 | 1 | - | fast | AAC | `2ae894c2eac8` |
| 64 | 596718 | 0.533 | 2560x1440 | Main@5.0 | 24 | 12 | 1 | - | fast | AAC | `ea65e16e4970` |
| 65 | 505347 | 0.363 | 2560x1440 | Main@5.0 | 24 | 8 | 1 | - | fast | AAC | `de40e2c7e154` |
| 66 | 503078 | 0.363 | 2560x1440 | Main@5.0 | 24 | 8 | 1 | - | fast | AAC | `fc51cc76f9c2` |
| 67 | 511319 | 0.363 | 2560x1440 | Main@5.0 | 24 | 8 | 1 | - | fast | AAC | `a7b9ed01332b` |
| 68 | 83715183 | 40.576 | 1920x1080 | High@4.2 | 24 | 973 | 33 | - | fast | AAC | `3fa300817f7a` |
| 69 | 83685215 | 40.576 | 1920x1080 | High@4.2 | 24 | 973 | 33 | - | fast | AAC | `d71372d4e483` |
| 70 | 53918832 | 40.576 | 1920x1080 | High@4.2 | 24 | 973 | 33 | - | fast | AAC | `a9d4badb1d4d` |
| 71 | 4152010 | 3.413 | 2560x1440 | Main@5.0 | 24 | 81 | 3 | - | fast | AAC | `291c38577da4` |
| 72 | 1718512 | 2.901 | 2560x1440 | Main@5.0 | 24 | 69 | 3 | - | fast | AAC | `37360541f9bb` |
| 73 | 1544395 | 1.280 | 2560x1440 | Main@5.0 | 24 | 30 | 1 | - | fast | AAC | `5714769d2890` |
| 74 | 3583731 | 4.203 | 2560x1440 | Main@5.0 | 24 | 100 | 4 | - | fast | AAC | `e9ca76c8e5f6` |
| 75 | 2949340 | 3.413 | 2560x1440 | Main@5.0 | 24 | 81 | 3 | - | fast | AAC | `364720e8caf6` |
| 76 | 3158951 | 3.413 | 2560x1440 | Main@5.0 | 24 | 81 | 3 | - | fast | AAC | `85df1c6510dd` |
| 77 | 3855999 | 3.413 | 2560x1440 | Main@5.0 | 24 | 81 | 3 | - | fast | AAC | `5381c2562da2` |
| 78 | 5277344 | 4.160 | 2560x1440 | Main@5.0 | 24 | 99 | 4 | - | fast | AAC | `662158c2c55f` |
| 79 | 4340857 | 4.160 | 2560x1440 | Main@5.0 | 24 | 99 | 4 | - | fast | AAC | `dd2eabd41324` |
| 80 | 13224699 | 12.288 | 2560x1440 | Main@5.0 | 24 | 294 | 10 | - | fast | AAC | `e61e76d50eb8` |
| 81 | 4355082 | 5.995 | 2560x1440 | Main@5.0 | 24 | 143 | 5 | - | fast | AAC | `357a18d0d3eb` |
| 82 | 5650481 | 5.995 | 2560x1440 | Main@5.0 | 24 | 143 | 5 | - | fast | AAC | `be4a5dea7ff6` |
| 83 | 11957809 | 6.272 | 1920x1080 | High@4.2 | 30 | 187 | 7 | - | fast | AAC | `beb29909f55c` |
| 84 | 11977261 | 6.507 | 1920x1080 | High@4.2 | 30 | 194 | 7 | - | fast | AAC | `2558c247aa12` |

End of design document (task c09, agent-33).
