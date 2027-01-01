# fix05 — real PS4 video decode backend + movie playback parity (helper agent-56)

## Summary

Independent helper verification of the fix05 integration candidate
`origin/agent-2/help-fix05` @ `50a60f91` (owner `58eb89f8` + a50 `9bf32356`
+ a33 `d78ed761` + a43 `a676018f`), focused on the prepared uniform720 movie
pack audio path (`Mp4Demuxer` edit-list handling → `Mp4MovieAudioPcmSource`
FDK-AAC decode → head trim / tail pad → `MovieAudioPlayback`).

Result: **PASS on host** with one real test-hardening fix and one documented
edge-case limitation. I regenerated all 85 prepared uniform720 movies from
the shipped originals with the branch's own `tools/ps4/prepare_movies.py`
and compared every prepared audio track decoded by the port's FDK-AAC source
against an independent FFmpeg 9.1 CLI decode: 84/84 audio tracks have equal
frame counts, all 84 have `elst media_time=1024`, `outputDelay=1024`,
`headTrimFrames=2048`, zero decode errors, verified zero-padded tails, and
84/84 match the FFmpeg CLI timeline (81 tracks are encoded silence and match
byte-for-byte; the 3 non-silent logos differ only by FDK-vs-FFmpeg decoder
rounding ≤ 4 LSB at lag 0, with the same last nonzero frame and zero tail).

I specifically investigated a suspected "double head trim"
(`headTrimFrames = outputDelay + editMediaTime = 2048`): **the suspicion is
refuted by measurement**. The additive formula is correct; no production
source change was made. I also found and fixed a host-dependent prepared-logo
golden in `dg_movie_audio_playback_tests` (it failed 1/9780 checks on a pack
generated on a different CPU) and added the prepared-pack evidence and test
comments here.

## Findings

1. **Additive head trim is correct (refuted double-trim bug).**
   * FDK `outputDelay=1024` is the decoder priming delay of the raw AAC
     stream. Prepared FFmpeg AAC `elst media_time=1024` is the encoder
     priming written by the muxer. They are distinct offsets; trimming their
     sum (2048) aligns the port PCM with FFmpeg CLI at lag 0.
   * Prepared `movie_68.mp4` (local-host pack: 1,902 AUs, `elst=1024`, 400
     zero-padded tail frames): port PCM sha256 `bc607568f3f834462fa93c0acea02f366a3d2dd703bbace1d780328973b0786b`
     (1,946,000 frames), FFmpeg CLI PCM sha256 `006b091c1ef54b8ceb359750f89361f7baf1fffda9dc8f1316d1d65da61691f3`;
     max_abs diff **4/65535**, MAE 0.3345; 2 s central window lag 0 MAE
     0.4106 vs 13,634.2 (+1024), 13,656.0 (-1024), 14,704.3 (+2048),
     14,820.4 (-2048); last nonzero frame 1,944,196 in both; tail 400 frames
     all zero in both; logos 68/69/70 all show the same statistics.
   * Original logo (`elst=0`, trim 1024): FDK PCM sha256
     `ca3949c3314757d852d583cf57f9c8bd7276e61bba0c37920c0420dfcc2b7ecc`
     (1,946,000 frames, published test anchor) vs FFmpeg CLI sha256
     `4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc`:
     max_abs 4, last nonzero frame 1,944,196 in both.
   * Synthetic proof (`syn/av.mp4`, 1.0 s 440 Hz stereo sine + testsrc H.264,
     FFmpeg AAC, `elst media_time=1024`): port probe line
     `open_ok=1 frames=48000 accessUnits=48 AUsDecoded=48 decodeErrors=0 tails=896 headTrim=2048 outputDelay=1024 editMediaTime=1024`.
     FDK raw (49,152 frames) matches the input sine at offset **2048**
     (MSE 100.67 on equal 46,080-frame windows) vs offset 0 = 7,026,628.6,
     1024 = 14,491,865.2, 3072 = 14,727,814.7; port PCM equals FDK
     raw[2048:] exactly (MSE 0.0) over 47,104 content frames plus 896 zero
     frames; port vs FFmpeg CLI content MSE 0.0507 (max_abs 1) with unique
     minimum at lag 0.

2. **Tail-zero nuance (limitation, not triggered by the shipped pack).**
   * In the synthetic clip the port zero-pads the last 896 frames
     (`AUs*1024 - 2048 = 47,104 < 48,000`) while FFmpeg CLI recovers signal
     through frame 47,999; the zero-padded tail accounts for the full-file
     MSE 78,047.96 despite content MSE 0.05.
   * In all 85 real prepared tracks the padded tail is silent: the 3 logos'
     last 400 frames are zero in both FDK and FFmpeg decodes (last nonzero
     1,944,196 in both), and the other 81 tracks are encoded silence. So the
     shipped game pack has no sample loss. A future non-silent track whose
     signal extends into its last `presentedFrames - (AUs*1024 - 2048)`
     frames would lose that tail to zero padding; if such content is ever
     added, the source needs FDK flush/extra-AU handling.

3. **Prepared pack is host-CPU dependent for the 3 long logos; fixed the
   fragile test golden.**
   * Regenerated with the exact branch script/args/FFmpeg 9.1 binary (sha256
     `ed8f66cb877087a96f5bbb40a2944f0e764f2ad8870d5cb647360d912e62bc07`,
     same as a2's manifest), **82/85 outputs are byte-identical** to a2's
     `prepared_720_manifest.json`; only logos 68/69/70 differ, each **+1
     byte** (local pack 118,386,372 B vs a2 118,386,369 B; pack digest
     `d4e39369…` vs `a670e088…`).
   * Repeated local runs are deterministic (`det/a.mp4 == det/b.mp4` sha256
     `683c4f667e4ddaf51b5837884ea49ae832dfdbdf5f0c0dd8b945fefb19a72c6d`);
     the host CPU here is Intel Xeon Platinum 8573C vs a2's AMD EPYC 7763;
     forcing `-cpuflags 0` on the same command changes both video and audio
     stream MD5s (`v:0` `25093592…`→`57933b7a…`, `a:0` `cb5aac5e…`→`ced234a5…`)
     and output size by -1067 B. FFmpeg's native AAC/x264 encoders are
     host-CPU/SIMD dependent.
   * Consequently a2's pinned prepared-logo PCM FNV
     (`movie_68.mp4 -> b0ce52ee0aa98ed8`) failed on this host
     (`f77ce5898924d23a`): before hardening
     `dg_movie_audio_playback_tests` was `checks=9780 failures=1`.
   * Fix: gate the pinned prepared FNV on the MP4 file SHA-256 matching the
     reference pack recorded in a2's manifest (movie_00
     `2d677fa4…`, movie_01 `5d57f5ef…`, movie_68 `6badd1ba…`); for any other
     regenerated pack, still verify headTrim=2048/frames/tailZeroFrames/
     padding and verify playback grain PCM equals a fresh sequential source
     decode. On the reference bytes the original golden is still enforced.

4. **Full prepared matrix (85 files, generated with exact recipe).**
   * 84 audio tracks + 1 no-audio (`movie_51.mp4` `T_FAM_RULE_CUTIN.mp4`,
     port fails closed, FFmpeg sees no audio); every original audio
     `elst media_time=0`, every prepared audio `elst media_time=1024`;
     only original `T_EVENT_010_090` has `ctts` (video elst 1000@24000).
   * Port vs FFmpeg CLI: 84/84 equal frame counts, 84/84 zero decode
     errors, 84/84 tail zero-padded frames all zero, 81 byte-identical
     silence, 3 logos max_abs 4, total tail zero frames 47,424; lag-0 is
     the best alignment for all 3 non-silent tracks (no lag-0 failures).
   * `movie_00.mp4` prepared: 52,000 frames, headTrim 2048, tail 800, PCM
     sha256 `6c723ebf7fe7876c11a4f5b6703c794f060a612ff1c6f816ec2f0ac79ae97a1c`
     identical to original movie0 and to FFmpeg CLI.

## Changes

* `tests/runtime/movie_audio_playback_tests.cpp`: added `sha256File()`,
  reference-pack file SHA-256 to the prepared `Expected` table, source-PCM
  consistency check for every prepared playthrough, and conditional pinned
  FNV enforcement (reference-pack bytes only, informational log for
  host-drifted regenerated packs); documented rationale in the file header.
* `tests/video/mp4_movie_audio_source_tests.cpp`: comment documenting why
  `outputDelay + editMediaTime` are distinct additive offsets and pointing
  at the independent FFmpeg evidence (no behavior change).
* `reports/evidence/fix05/agent56/`: `README.md`,
  `prepared_parity_summary.json` (compact 85-track summary),
  `prepared_parity_tracks.tsv`, `prepared_pack_crosscheck.json`,
  `real_media_alignment.json`, `synthetic_trim_proof.json`,
  `host_tests_source_after.txt`, `host_tests_playback_after.txt`.
* `reports/helpers/fix05-agent-56.md` (this report).
* **No production source changes**: `mp4_movie_audio_source.cpp`,
  `mp4_demuxer.cpp`, `aac_decoder.cpp`, `movie_audio_playback.cpp` were
  reviewed against the independent decode and require no change for the
  shipped pack.

## Verification

All commands were run on agent-56 (`C:\dgps4-a56\work\fix05_agent56`); only
derived small evidence is committed (no game media/binaries). Tool versions:
MinGW g++ 15.2.0, CMake 3.31.6, Ninja, Python 3.12.10, FFmpeg 9.1
essentials (zip sha256 `b9bbbb3acece000cbeec994f856649354e52c773807841e78908374b24d658fd`),
FDK-AAC v2.0.3 source tarball sha256
`e25671cd96b10bad896aa42ab91a695a9e573395262baed4e4a2ff178d6a3a78`
(host lib `aac_host/libdg_aac.a` sha256 `87b91956f950dd272c35efd69bcf5b16496a902f78e83d5c440e281ee4bb2ab6`).

```powershell
# prepare all 85 uniform720 outputs (85/85 passed, 249.5 s)
python tools\ps4\prepare_movies.py --source-manifest <scratch>\extracted_manifest_a56.json `
  --source-dir <scratch>\orig_videos --out-dir <scratch>\prepared_720 `
  --output-manifest <scratch>\prepared_720_manifest.json --policy uniform720 `
  --ffmpeg <scratch>\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffmpeg.exe `
  --ffprobe <scratch>\ffmpeg\ffmpeg-9.1-essentials_build\bin\ffprobe.exe --x264-threads 1 --jobs 4
# -> 85 outputs, 484,012,981 B -> 118,386,372 B; 82/85 sha256 equal a2 manifest;
#    indices 68,69,70 +1 byte each; pack_digest_sha256=d4e3936963cb1e1dba35223b641103b656b65832edce2dc0eaadb67c9fc26ab3

# full parity run (probe_port_audio.exe links branch Mp4MovieAudioPcmSource+FDK)
python run_parity.py
# -> files=85 with_audio=84 without_audio=1; frames_equal=84; sha_equal=81;
#    port_decode_errors_zero=84; audio_elst_media_time_1024=84; head_trim_2048=84;
#    max_abs_diff_overall=4; max_mae_overall=0.3345146; silent_tracks=81;
#    tail_zero_frames_total=47424; lag0_best_count=3; lag0_not_best=[]

# host build + tests (after test hardening)
cmake -S wt_a2 -B build_host -G Ninja -DCMAKE_BUILD_TYPE=Release `
  -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DDG_BUILD_TESTS=ON `
  -DDG_VIDEO_ENABLE_FFMPEG=OFF -DDG_VIDEO_ENABLE_OPENH264=OFF -DDG_VIDEO_ENABLE_AAC=ON `
  -DDG_AAC_INCLUDE_DIR=<scratch>/fdk/fdk-aac-2.0.3 -DDG_AAC_LIBRARY=<scratch>/aac_host/libdg_aac.a
cmake --build build_host --target dg_movie_audio_source_tests dg_movie_audio_playback_tests -j 4
$env:DG_VIDEO_ORIGINAL_DIR="<scratch>\orig_videos"; $env:DG_VIDEO_MOVIE_DIR="<scratch>\prepared_720\movies"
.\build_host\bin\dg_movie_audio_source_tests.exe
# -> contract OK; originals movies=85 withAudio=84 withoutAudio=1 logos=3 totalFrames=16916800
#    totalAUs=16642 tailZeroFrames=0 seekComparisons=333 logoPcmSha256=ca3949c3...;
#    prepared files=85 checked=84 seekComparisons=336; checks=72804 failures=0
.\build_host\bin\dg_movie_audio_playback_tests.exe
# BEFORE hardening: playback_prepared movie_68 FNV f77ce5898924d23a != b0ce52ee0aa98ed8; checks=9780 failures=1
# AFTER hardening: playback_prepared referencePackFiles=2 hostDriftedFiles=1;
#    playback_originals logo sha256=ca3949c3...; checks=9785 failures=0
```

Raw evidence: `reports/evidence/fix05/agent56/` (full 85-track TSV/JSON,
crosscheck JSON, synthetic proof JSON, test logs). Not verified by agent-56:
OpenH264/GNM/AudioOut on PS4 hardware, and the other host suites a2 reported
(a2's `50a60f91` header documents 10 suites PASS and ELF closure
`91a2b605`; I reproduced only the two audio source/playback suites above).

## Handoff / Next steps

* Merge/cherry-pick commit(s) from `agent-56/help-fix05` (based on
  `origin/agent-2/help-fix05` @ `50a60f91`). The two test-file edits are
  small and self-contained; evidence files are additive under
  `reports/evidence/fix05/agent56/`.
* Keep `headTrimFrames = outputDelay + editMediaTime`; do not change it to
  `max()`. Any future pack regeneration must be compared against the
  reference-pack file sha256 when using pinned prepared FNV constants.
* **Console-PENDING:** no PS4 hardware was available; GNM video + OpenH264 +
  AudioOut playback of boot logos/movies on a real PS4, including the
  user-reported crash fix, still needs final-package console verification by
  the console/CI owners.
* Known edge-case limitation to document: FDK-only transfer path zero-pads
  tracks whose real signal reaches the final
  `presentedFrames - (AUs*1024 - 2048)` frames; none of the 85 shipped
  movies are affected (81 silent, logos silent over the final 400 frames).
