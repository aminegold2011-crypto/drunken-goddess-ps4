# fix05 — agent-42 helper: AAC wrapper correctness fixes (D1/D2/D3/D4/M1)

## Summary

Base: `origin/agent-44/fix05` @ `973c6bec9ba8dea569897a281d7eae4195a7c1d0`.
Branch: `agent-42/help-fix05`.

I fixed the five defects reported against the owner's FDK-AAC wrapper
(`src/video/aac_decoder.{h,cpp}`) and extended the host tests
(`tests/video/aac_decode_tests.cpp`) with independent before/after probes on the
original EN boot logo and all 85 original movies:

- **D1** real FDK `AAC_DECODER_ERROR` bitfield names (`UNKNOWN=0x5`,
  `NOT_ENOUGH_BITS=0x1002`, `OUTPUT_BUFFER_TOO_SMALL=0x200C`,
  `DECODE_FRAME_ERROR=0x4004`, ...) instead of the wrong 1..33 ordinal table;
  added public `aacFdkErrorName(uint32_t)`.
- **M1** parse the MPEG-4 AudioSpecificConfig baseline fields in `open()` so
  `info()` reports real sample rate / channels / frameSize / outputDelay before
  the first decode (FDK's `CStreamInfo` is zero until then).
- **D3** reject an undersized `pcmOut` **before** Fill/DecodeFrame using the known
  frame size, so the access unit is not consumed; retry and following AUs are
  byte-identical to the reference.
- **D2** document and test the raw-transport whole-access-unit contract: a split
  or truncated AU is a decode error (`needMoreInput` stays false), not a
  "need more input" request; reopen the decoder after a failed decode.
- **D4** `flush()` is now a validated no-op (`framesWritten=0`, output untouched):
  presented movie audio is fully covered by `decodeAccessUnit` + head trim +
  duration clip; FDK `AACDEC_FLUSH` can emit 1-2 past-duration filterbank-tail
  blocks and then all-zero blocks forever.

Only the AAC wrapper, its tests, test registration, and evidence are changed.
No build scripts/workflow (a50/a47 D5/D6), `Mp4Demuxer`, production
`MovieAudioPcmSource`/VideoService routing (a47/a10), or boot-logo presentation
(a33) files were touched.

## Findings (confirmed by probes)

Baseline = owner snapshot `973c6bec`; fixed = this branch. Both linked the same
pinned FDK-AAC v2.0.3 host archive
(`work\fix05_deps\out\aac-host\libdg_aac.a`, 1,241,074 B, sha256
`f8fca187485dcb082ad9e6613ebdb3abb5ab77105127305671130c59e08a95fb`) and
OpenH264 v2.6.0 host archive (586,634 B, sha256
`a3fe5980000321662d3c3baabe3454ca992315cf4fad069473d7c31115fa0c73`).

1. **D1 confirmed.** `work/fix05_build/probe_aac2_baseline.exe` on the original
   logo: malformed ASC `{17 80 00 00 00 08}` -> `ConfigRaw failed:
   AAC_DEC_NOT_ENOUGH_BITS` although FDK returned `AAC_DEC_UNKNOWN (0x5)`;
   truncated AU -> `AAC_DEC_ERROR_16388` (`0x4004`). Fixed outputs
   `AAC_DEC_UNKNOWN` and `AAC_DEC_DECODE_FRAME_ERROR`. All 33 FDK enum values
   plus an unknown code are pinned by tests.
2. **M1 confirmed.** Baseline `info()` after `open({0x11,0x90})`:
   `sr=0 ch=2 frame=1024 delay=0` (channels hardcoded 2). Fixed:
   `sr=48000 ch=2 frame=1024 delay=1024`. A mono ASC `{0x11,0x88}` reports
   `sr=48000 ch=1 frame=1024 delay=1024`. Direct FDK probe confirmed
   `CStreamInfo` is zeroed after `ConfigRaw` and fills in only after the first
   `DecodeFrame` (`sr=48000 ch=2 frames=1024 delay=1024`).
3. **D3 confirmed.** Baseline with `maxFramesPerChannel=512` on logo AU 12:
   error `output buffer too small for 1024 frames` after FDK had already
   consumed the AU; retry of AU 12 differed from reference by max abs 34180,
   and AU 13 by 29217. Fixed rejects before Fill/DecodeFrame with
   `output buffer too small: need 1024 frames per channel, got 512 (access unit
   not consumed)`; retry AU 12 and next AU 13 both have maxDiff 0 vs reference.
   Direct FDK probe also showed `OUTPUT_BUFFER_TOO_SMALL (0x200C)` consumes the
   AU (retry big returns `NOT_ENOUGH_BITS (0x1002)`, next AU matches reference).
4. **D2 confirmed.** On non-silent logo AU 12, direct FDK `TT_MP4_RAW` split
   halves return `DECODE_FRAME_ERROR (0x4004)` / `INVALID_CODE_BOOK (0x4006)`,
   and subsequent AUs differ from reference (`maxDiff` 26329/26849); a truncated
   AU taints overlap-add history. `needMoreInput` is only set on
   `AAC_DEC_NOT_ENOUGH_BITS`, which raw whole-AU calls do not produce. The fixed
   wrapper documents this contract, reports the real symbolic error, keeps
   `needMoreInput=false`, and tests that reopen() restores byte-exact decode of
   AUs 0..3.
5. **D4 confirmed/refined.** Baseline `flush()` wrote 1024 frames per call (up
   to `maxCalls=16`), appending zeros after real decoding; owner's `decodeTrack`
   appended up to 16 blocks and only matched presentation because the target
   duration clipped them. Raw FDK probe after 2 AUs showed `AACDEC_FLUSH` emits
   the delayed filterbank tail (`nonzero=1138`, then `1092`, then 0 forever);
   after the complete 1902-AU logo all 4 flush calls were zero because the final
   AUs are silent. Thus the accurate statement is "1-2 past-duration tail blocks
   then all-zero forever", not "always zero". The wrapper still makes `flush()`
   a validated no-op for movie presentation: N AUs emit `N*frameSize` frames,
   head trim `outputDelay=1024`, and all 84 audio-bearing originals present
   `16,916,800` frames with 0 padded frames (presentation ends before the raw
   tail). Callers must not append flush blocks.
6. **All-original regression parity.** 85 originals (84 with audio, 1 without,
   0 non-LC): 16,642 AUs decoded, 0 failures, presented frames 16,916,800,
   hash64 `57d6d32059f9047e` — identical to baseline `973c6bec`. Video
   original-movie sweep also unchanged (85 movies, 0 failed, 1 B-frame movie,
   1665 frames).

## Changes

| File | Change |
| --- | --- |
| `src/video/aac_decoder.h` | Added `aacFdkErrorName()`; documented ASC pre-decode info, whole-AU-only/`needMoreInput`/reopen-after-error contract, D3 no-consume buffer precheck, and D4 validated no-op `flush()` semantics. |
| `src/video/aac_decoder.cpp` | Added bit-level AudioSpecificConfig parser (AOT incl. escape, sampling frequency index/explicit 24-bit rate, channel config 1-7/11-14) used as pre-decode fallback for `info()` and output-delay 1024 for AAC-LC; symbolic FDK error mapping using `AAC_DEC_*` constants + hex fallback; D3 precheck of `expectedFrames > maxFramesPerChannel` before Fill/DecodeFrame with explicit "(access unit not consumed)" error; D4 `flush()` returns true with `framesWritten=0` on valid args and false on closed/null/zero buffer; stub build also defines `aacFdkErrorName`; corrected inaccurate comments. |
| `tests/video/aac_decode_tests.cpp` | Pin all 33 FDK error names + unknown `0x1234`; M1 stereo + mono pre-decode `info()` checks; D4 no-op and bad-argument checks; new `ps4_aac_au_semantics` test on original logo AU 12/13: D3 rejected AU preservation with byte-exact retry/next AU, D4 no-op after real decode, D2 truncated-AU `AAC_DEC_DECODE_FRAME_ERROR`/`needMoreInput=false`/clean reopen vs reference; `decodeTrack` flush loop simplified to one validated no-op call. |
| `tests/video/ps4_test_main.cpp` | Registered `ps4_aac_au_semantics`. |
| `reports/evidence/fix05/agent42/*.log` | Force-added evidence logs (gitignored `*.log`): baseline/fixed full original runs, default AAC-ON run, AAC-OFF stub run, baseline/fixed wrapper probe outputs, direct FDK probe. |

Source/evidence file hashes (SHA-256):

```text
9de5f3d63dc8b9104562756685cc0351a42d4db13ec8531704a0ccd247a3c72e  src/video/aac_decoder.cpp (18727 B)
2a95be939291cb2d072968a43681123afb47a5780b303c41c074adbdf34b3549  src/video/aac_decoder.h (4880 B)
4c388973a0f9792946d28a96b13a3accb0bd1fad7b17387bbf82315d6b83ba86  tests/video/aac_decode_tests.cpp (29239 B)
51c448324bd1d966fde461daf1b7d22ed213209a90b4ca1a3b73cf0825201cad  tests/video/ps4_test_main.cpp (3661 B)
862a43c641bd36546324089d8de8f7011b5313e20529b5dce5a76aba973ba665  reports/evidence/fix05/agent42/baseline_originals.log (32372 B, LF)
7a6f336b8c2d39f0083e4bfe925aa35ec653a4549af9dfa9763e530a94c88c64  reports/evidence/fix05/agent42/fixed_originals.log (32511 B, LF)
541b58ea337e9b058747e833a8b0a5934ad6d4812b12d8fd6fe2279c339625b6  reports/evidence/fix05/agent42/fixed_default.log (1308 B, LF)
1c360745c5954f1d876893e670f370a2f4b355cfe56bac586e38374cda24edb8  reports/evidence/fix05/agent42/aacoff_default.log (1301 B, LF)
e1fc4e5a9150e0e38f14689e03242fa214fd6e138c37420b8b868959a5fa277f  reports/evidence/fix05/agent42/probe_aac2_baseline.log (517 B, LF)
8b0939b60204ff7a9bdcb00f1053943a26030edc97715a0c906e665bf4429f99  reports/evidence/fix05/agent42/probe_aac2_fixed.log (562 B, LF)
f7f8df16356dac144b703cdb2252c50a17ec8a04d99a94264df2b721aa3fa3a5  reports/evidence/fix05/agent42/probe_fdk2.log (1274 B, LF)
```

No original game media, binaries, or secrets were committed. The probe sources
and extracted original movies stay under `C:\dgps4-a42\work\fix05_*`.

## Verification

Host environment: Windows RDP `C:\dgps4-a42`, MinGW g++ 14.2.0, CMake/Ninja.
FFmpeg 9.1 CLI under `C:\tools\ffmpeg\ffmpeg-9.1-essentials_build\bin` was used
only earlier to extract the 85 originals into `work\fix05_orig_video`
(484,012,981 B), not linked by the decoder.

Host test build (`work\fix05_build\video`, RelWithDebInfo, Ninja):

```powershell
cmake -S repo\tests\video -B work\fix05_build\video -G Ninja `
  -DCMAKE_BUILD_TYPE=RelWithDebInfo -DCMAKE_CXX_COMPILER=g++ `
  -DDG_VIDEO_ENABLE_FFMPEG=OFF -DDG_VIDEO_ENABLE_OPENH264=ON `
  -DDG_OPENH264_INCLUDE_DIR=C:/dgps4-a42/work/fix05_deps/openh264-2.6.0/codec/api/wels `
  -DDG_OPENH264_LIBRARY=C:/dgps4-a42/work/fix05_deps/out/openh264-host/libdg_openh264.a `
  -DDG_VIDEO_ENABLE_AAC=ON `
  -DDG_AAC_INCLUDE_DIR=C:/dgps4-a42/work/fix05_deps/fdk-aac-2.0.3 `
  -DDG_AAC_LIBRARY=C:/dgps4-a42/work/fix05_deps/out/aac-host/libdg_aac.a
cmake --build work\fix05_build\video --target dg_video_ps4_tests
```

Runs on the final tree (both exit 0):

```text
default (DG_VIDEO_ORIGINAL_DIR unset):
  ps4_aac_decoder_contract: FDK-AAC wrapper compiles in; open/close/error paths OK
  ps4_aac_au_semantics: skipped (no DG_VIDEO_ORIGINAL_DIR)
  PASS 1846 checks

DG_VIDEO_ORIGINAL_DIR=C:\dgps4-a42\work\fix05_orig_video:
  ps4_aac_decoder_contract: FDK-AAC wrapper compiles in; open/close/error paths OK
  ps4_aac_au_semantics: AU=12 ref_nz=2048 D3_preserved=1 D2_truncated_error=1 M1_predecode_info=1 reopen_clean=1
  aac-original-movies: movies=85 with_audio=84 without_audio=1 non_lc=0 failed=0 access_units=16642 pcm_frames=16916800 hash64=57d6d32059f9047e elapsed_ms=1413
  original-movies: movies=85 failed_movies=0 bframe_movies=1 frames_decoded=1665 elapsed_ms=70906
  PASS 4911 checks

baseline 973c6bec (same host build):
  aac-original-movies: ... access_units=16642 pcm_frames=16916800 hash64=57d6d32059f9047e
  PASS 4731 checks
```

Stub build (`work\fix05_build\video_aacoff`, `DG_VIDEO_ENABLE_AAC=OFF`):

```text
ps4_aac_decoder_contract: stub fail-closed (DG_VIDEO_ENABLE_AAC=OFF)
ps4_aac_au_semantics: skipped (DG_VIDEO_ENABLE_AAC=OFF)
PASS 1787 checks (exit 0)
```

Before/after wrapper probe on `T_PRERENDER_OP_EN.mp4` (exact logs in
`reports/evidence/fix05/agent42/probe_aac2_{baseline,fixed}.log`):

```text
baseline 973c6bec:
  M1 pre-decode info: sr=0 ch=2 frame=1024 delay=0
  D1 badASC: AAC: aacDecoder_ConfigRaw failed: AAC_DEC_NOT_ENOUGH_BITS
  D3 small(512): output buffer too small for 1024 frames
  D3 retry AU12 maxDiff_vs_ref=34180; next AU13 maxDiff_vs_ref=29217
  D2 truncated(452/905): needMoreInput=0 AAC_DEC_ERROR_16388
  D4 flush(maxCalls=4): framesWritten=1024
fixed agent-42:
  M1 pre-decode info: sr=48000 ch=2 frame=1024 delay=1024
  D1 badASC: AAC: aacDecoder_ConfigRaw failed: AAC_DEC_UNKNOWN
  D3 small(512): output buffer too small: need 1024 frames per channel, got 512 (access unit not consumed)
  D3 retry AU12 maxDiff_vs_ref=0; next AU13 maxDiff_vs_ref=0
  D2 truncated(452/905): needMoreInput=0 AAC_DEC_DECODE_FRAME_ERROR
  D4 flush(maxCalls=4): framesWritten=0 (output buffer untouched)
```

Static/diff checks: `git -C repo diff --check` exit 0 (no whitespace errors).
All 16,642 original AUs decoded with the test's `decodeTrack` using a single
no-op `flush()` call; hash64 and presented frame count match baseline.

Limits (not claimed): no OpenOrbis cross-build, no `libdg_aac.a --variant orbis`
build, and no PS4 console/ELF audio playback test were run on this Windows RDP.
Those remain for the owner/a50/a47 D6 production closure and Linux CI/console.

## Handoff / Next steps

1. Owner agent-44: cherry-pick/integrate the commit on `agent-42/help-fix05`
   (4 source/test files) onto `agent-44/fix05`; it is based directly on
   `973c6bec` and does not overlap build scripts/workflow, `Mp4Demuxer`,
   `MovieAudioPcmSource`/`MovieAudioSource` wiring, or boot-logo presentation.
2. Any caller that still loops `flush()` and appends `framesWritten` blocks
   (e.g. earlier `decodeTrack`/production PCM adapter) can call `flush()` once
   or ignore it: it now always writes 0 frames and returns true on valid args.
   Do not add flush blocks to raw PCM; trim `outputDelay` (1024 AAC-LC) and clip
   to MP4 presentation duration as before.
3. Keep the whole-AU contract when wiring production `MovieAudioPcmSource`:
   pass each `Mp4Demuxer` audio access unit in one `decodeAccessUnit` call; on a
   decode failure count/flag it and `open()` a fresh `AacDecoder` before
   resuming. Do not rely on `needMoreInput` for raw split/truncated AUs.
4. D6/integration: keep `DG_VIDEO_ENABLE_AAC=ON` in Orbis runtime/full-package
   builds with pinned FDK v2.0.3 (tarball sha256
   `e25671cd96b10bad896aa42ab91a695a9e573395262baed4e4a2ff178d6a3a78`) and
   add an ELF closure check for the real decoder symbols; then run the 85-file
   host suite and, when available, console audio/AV-sync verification (console
   status PENDING).
