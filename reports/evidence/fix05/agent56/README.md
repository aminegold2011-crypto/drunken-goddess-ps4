# fix05 agent-56 evidence — prepared uniform720 pack audio parity and trim verification

Independent helper verification of the fix05 integration candidate
`origin/agent-2/help-fix05` @ `50a60f91` (owner 58eb89f8 + a50 9bf32356 +
a33 d78ed761 + a43 a676018f). All commands ran on agent-56's Windows VM
(`C:\dgps4-a56`, Intel Xeon Platinum 8573C, 4 logical CPUs, 16.9 GB free);
originals came from `C:\dgps4-cache\original` via `python bin\ps4-fetch.py
ensure` (85 movie files extracted with `tools/video/extract_videos.py`,
484,012,981 B). No original media is committed here — only hashes, counts
and derived compact JSON/markdown evidence.

## What was verified

1. **Prepared uniform720 pack regenerated from scratch** with the branch's own
   `tools/ps4/prepare_movies.py --policy uniform720` (FFmpeg 9.1 essentials
   sha256 `ed8f66cb877087a96f5bbb40a2944f0e764f2ad8870d5cb647360d912e62bc07`,
   same sha as a2's manifest; `--x264-threads 1 --jobs 4`). All 85 outputs
   generated and verified (85/85 passed, inputs 484,012,981 B -> outputs
   118,386,372 B).
   * Cross-check against `reports/evidence/fix05/agent2/prepared_720_manifest.json`:
     **82/85 outputs byte-identical** (same sha256/bytes); only the three
     40.54 s logos (indices 68/69/70, `T_PRERENDER_OP_{EN,JP,SC}.mp4`) differ,
     each **+1 byte**, deterministically on this host. Host CPU differs from
     a2's (Intel Xeon Platinum 8573C vs AMD EPYC 7763), and forcing
     `-cpuflags 0` on the exact ffmpeg command changes both the video and
     audio elementary stream MD5s (and size by -1067 B). FFmpeg's native
     AAC/x264 encoders are host-CPU/SIMD dependent; see
     `prepared_pack_crosscheck.json`.
   * Consequence: a2's `dg_movie_audio_playback_tests` pinned prepared-logo
     PCM FNV constants (`movie_68.mp4 -> b0ce52ee0aa98ed8`) failed 1/9780
     checks on this host (`f77ce5898924d23a`). Fixed in this branch by gating
     the pinned FNV on the recorded reference-pack file SHA-256; see below.

2. **Full 85-title prepared audio parity: port FDK-AAC source vs independent
   FFmpeg CLI decode** (`prepared_parity_summary.json`,
   `prepared_parity_tracks.tsv`; probe reads the real
   `Mp4MovieAudioPcmSource` = `Mp4Demuxer` + `AacDecoder`/FDK-AAC v2.0.3 host
   library sha256 `87b91956f950dd272c35efd69bcf5b16496a902f78e83d5c440e281ee4bb2ab6`):
   * 85 files: 84 with AAC audio, 1 without audio (`movie_51.mp4`,
     `T_FAM_RULE_CUTIN.mp4`; fails closed, FFmpeg also sees no audio).
   * All 84 audio tracks: audio `elst` media_time = 1024, source
     `outputDelay` = 1024, `headTrimFrames` = 2048 (sum), 0 decode errors,
     0 failures, `tailZeroFrames` all zero-padded frames verified all-zero.
   * Frames: **84/84 port frames == FFmpeg CLI frames**; total tail zero-pad
     47,424 frames across 84 tracks.
   * 81/84 tracks are encoded digital silence (`port PCM sha256 == FFmpeg
     PCM sha256`, max_abs_diff = 0). The 3 logos are the only non-silent
     tracks; FDK vs FFmpeg decoder rounding differs by at most **4 LSB**
     (max_abs=4/65535, MAE 0.3345, content-aligned), same last nonzero frame
     **1,944,196** in both, same 400-frame all-zero tail in both, and the
     2 s central-window lag test picks lag 0 (MAE 0.41) against ±1024/2048
     (MAE 13,634–14,820) for all 3 logos.
   * `movie_00.mp4` prepared (52,000 frames, silence): port PCM sha256
     `6c723ebf7fe7876c11a4f5b6703c794f060a612ff1c6f816ec2f0ac79ae97a1c`
     equals FFmpeg CLI byte-for-byte; headTrim 2048, tail pad 800.

3. **Additive head trim proven against decoder-independent references**
   (`synthetic_trim_proof.json`, `real_media_alignment.json`):
   * The suspected "double trim" (`outputDelay + editMediaTime` = 2048) is
     **correct, not a bug**: FDK `outputDelay=1024` is the decoder priming
     delay of the raw AAC stream; prepared FFmpeg AAC `elst media_time=1024`
     is the encoder priming recorded by the muxer. They are distinct offsets.
   * Original logo (`elst media_time=0`, trim 1024): port PCM sha256
     `ca3949c3314757d852d583cf57f9c8bd7276e61bba0c37920c0420dfcc2b7ecc`
     (1,946,000 frames; published FDK golden in tests) vs FFmpeg CLI sha256
     `4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc`:
     max_abs 4, same last nonzero frame 1,944,196.
   * Prepared logo local-host pack (file sha256 `683c4f66...`): port PCM
     sha256 `bc607568f3f834462fa93c0acea02f366a3d2dd703bbace1d780328973b0786b`,
     1,946,000 frames, headTrim 2048, 1902 AUs, 0 decode errors, tail 400
     zero frames; FFmpeg CLI PCM sha256
     `006b091c1ef54b8ceb359750f89361f7baf1fffda9dc8f1316d1d65da61691f3`,
     max_abs 4, MAE 0.3345, lag 0 MAE 0.41 vs 13,634 at +1024 / 13,656 at
     -1024 / 14,704 at +2048 / 14,820 at -2048.
   * Synthetic 1.0 s 440 Hz stereo sine + testsrc H.264 encoded by FFmpeg AAC
     with `elst media_time=1024` (`syn/av.mp4` in scratch, not committed):
     port probe `open_ok=1 frames=48000 accessUnits=48 AUsDecoded=48
     decodeErrors=0 tails=896 headTrim=2048 outputDelay=1024 editMediaTime=1024`.
     FDK raw = 49,152 frames; raw vs input sine MSE (equal 46,080-frame
     window, both channels): offset 0 = 7,026,628.6; 1024 = 14,491,865.2;
     **2048 = 100.67** (minimum, max_abs 166); 3072 = 14,727,814.7.
     Port PCM == FDK raw[2048:] exactly (MSE 0.0) over 47,104 content frames
     plus 896 zero frames.
   * **Tail-pad nuance:** the 48-AU synthetic stream yields only 47,104 real
     frames after trimming 2048, so the port zero-pads the last 896 frames
     while FFmpeg CLI recovers content through frame 47,999 (port vs FFmpeg
     content MSE 0.0507, max_abs 1 over the 47,104 common frames; full-file
     MSE 78,047.96 = solely from the 896 zero-padded tail; lag 0 is still the
     unique minimum). In the real prepared pack the logos' last 400 frames
     are already all-zero in both decoders (last nonzero frame 1,944,196 in
     both), and 81/84 tracks are silence, so the shipped pack has no sample
     loss. A hypothetical future non-silent track with signal in its final
     896 frames would be truncated to silence by the FDK-only transfer
     path; this is a documented limitation, not observed in the game's 85
     movies.

4. **Host tests reproduced and hardened** (`host_tests_source_after.txt`,
   `host_tests_playback_after.txt`):
   * `dg_movie_audio_source_tests` with `DG_VIDEO_ORIGINAL_DIR` and
     `DG_VIDEO_MOVIE_DIR`: **checks=72,804 failures=0** (originals:
     movies=85 withAudio=84 withoutAudio=1 logos=3 totalFrames=16,916,800
     totalAUs=16,642 tailZeroFrames=0 seekComparisons=333
     logoPcmSha256=ca3949c3...; prepared: files=85 checked=84
     seekComparisons=336).
   * `dg_movie_audio_playback_tests`: before hardening **checks=9,780
     failures=1** (prepared movie_68 FNV mismatch due to host-dependent
     pack); after gating the pinned prepared FNV on reference-pack file
     SHA-256 and adding source-consistency verification: **checks=9,785
     failures=0** (`referencePackFiles=2 hostDriftedFiles=1` on this host;
     originals logo sha256 `ca3949c3...` anchor unchanged; all 3 prepared
     structural checks headTrim=2048/frames/tailZeros/padding still pass).

## Commands

```powershell
# originals + FFmpeg 9.1 essentials + FDK-AAC 2.0.3 source (tarball sha256 e25671cd...)
python bin\ps4-fetch.py ensure
python tools\video\extract_videos.py --out-dir <scratch>\orig_videos `
  --manifest <scratch>\extracted_manifest_a56.json `
  --ffmpeg <ffmpeg.exe> --ffprobe <ffprobe.exe>
python scripts\ps4\ci\build_aac.py --variant host --src <scratch>\fdk\fdk-aac-2.0.3 `
  --out-dir <scratch>\aac_host --cxx C:/mingw64/bin/g++.exe --ar C:/mingw64/bin/ar.exe --jobs 4

# prepared uniform720 pack (exact, reproducible on a given host)
python tools\ps4\prepare_movies.py --source-manifest <scratch>\extracted_manifest_a56.json `
  --source-dir <scratch>\orig_videos --out-dir <scratch>\prepared_720 `
  --output-manifest <scratch>\prepared_720_manifest.json --policy uniform720 `
  --ffmpeg <scratch>\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffmpeg.exe `
  --ffprobe <scratch>\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffprobe.exe --x264-threads 1 --jobs 4

# host build (MinGW g++ 15.2.0, CMake 3.31.6, Ninja; FDK-AAC ON, FFmpeg/OpenH264 OFF)
cmake -S wt_a2 -B build_host -G Ninja -DCMAKE_BUILD_TYPE=Release `
  -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DDG_BUILD_TESTS=ON `
  -DDG_VIDEO_ENABLE_FFMPEG=OFF -DDG_VIDEO_ENABLE_OPENH264=OFF -DDG_VIDEO_ENABLE_AAC=ON `
  -DDG_AAC_INCLUDE_DIR=<scratch>/fdk/fdk-aac-2.0.3 -DDG_AAC_LIBRARY=<scratch>/aac_host/libdg_aac.a
cmake --build build_host --target dg_movie_audio_source_tests dg_movie_audio_playback_tests -j 4
$env:DG_VIDEO_ORIGINAL_DIR = "<scratch>\orig_videos"
$env:DG_VIDEO_MOVIE_DIR = "<scratch>\prepared_720\movies"
.\build_host\bin\dg_movie_audio_source_tests.exe
.\build_host\bin\dg_movie_audio_playback_tests.exe

# independent FFmpeg CLI reference PCM for a prepared/original movie
ffmpeg -hide_banner -nostdin -y -loglevel error -i movie_68.mp4 -vn -f s16le -acodec pcm_s16le out.pcm
```

Scratch root for all local work: `C:\dgps4-a56\work\fix05_agent56`
(not committed; contains probes, FFmpeg/FDK builds, extracted originals and
generated packs). The probe executables link the branch's actual
`src/video/mp4_movie_audio_source.cpp`, `mp4_demuxer.cpp`, `aac_decoder.cpp`
and FDK-AAC host library.

## Limits / console PENDING

No PS4 hardware or OpenOrbis runtime was used by agent-56. Host-level
demux/FDK-AAC decode/head-trim/tail-pad/seek/playback-grain behavior is
verified above; **PS4 console playback through GNM video + OpenH264 decode +
AudioOut speakers remains console-PENDING** (needs the final package run on
a PS4 with logs). The `-cpuflags 0` result shows encoder bytes are host
dependent, so CI/packaging hosts should regenerate and validate the pack on
their own host rather than assume a2's manifest byte hashes.
