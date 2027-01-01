# fix05 — agent-12 helper: original-media decode parity probe, PS4 ELF decode-closure proof, P01-D Single-VideoService + audio/AAC wiring review

Branch: `agent-12/help-fix05` (from `origin/main`). Report: `reports/helpers/fix05-agent-12.md`.
Review target: `origin/agent-2/p95` @ `a520f1f1` (`C:\dgps4-a12\work\fix05_p95_wt`) and canonical
candidate ELF `C:\dgps4-a12\work\cand_a44\out\drunken_goddess.elf` (p95 build from `5ad3c14a`,
`render_ps4_gnm=ON`, no OpenH264 args). Evidence: `reports/evidence/fix05/agent12/`
(24 files + `provenance.json`); tools: `tools/ps4/fix05/agent12/`.

## Summary

Helper deliverables for fix05 (no product source edits; review, probes, cross-builds, proposal docs):

1. **Original + prepared media decode parity probe** (`tools/ps4/fix05/agent12/probe_video_media.py`):
   independently decoded all **85 original movies** extracted from the UE5 pak and all **85 uniform720
   prepared movies** (`bundle_v2/video/movie_00..84.mp4`) with FFmpeg 9.1 (`ffprobe` + `ffmpeg` framehash
   muxer + `s16le` PCM sha256) and pure-Python ISO-BMFF box parsing. Original boot logos EN/JP/SC are
   1920x1080 High@L4.2, 24/1 fps, 973 frames, 40.541667 s, AAC-LC 48 kHz stereo 1,946,000 PCM frames with
   identical audio PCM sha256 `4a828b2f…`; all 85 originals match the extracted manifests with 0 mismatches
   (8,827 checks). Prepared pack is 85x 1280x720 High@L4.0, 8,811 frames, 0 ctts / 0 packets pts!=dts;
   0 mismatches against the uniform720 manifest and bundle_v2 lock/fragment; the only original-vs-prepared
   difference (1/1,014 checks) is the original `T_FAM_RULE_CUTIN.mp4` mdhd metadata 41,999 vs 42,000 ticks
   (41.67 µs, metadata only; decoded frames/PCM identical).
2. **PS4 ELF decode-closure proof + build root cause** (`tools/ps4/fix05/agent12/check_elf_decode_closure.py`,
   `ci_closure_and_archive_notes.md`, `elf_closure_check.json`, `elf_closure_summary.json`): built OpenH264
   v2.6.0 **Orbis** `libdg_openh264.a` (680,894 B sha256 `b6b52ad1…`) and the GNM prerequisites (psbc exe,
   7 validated `*.sb` shaders, `libopengnm.a` 440,932 B `fd82adff…`), then cross-built `drunken_goddess` on the
   p95 `a520f1f1` tree with `DG_VIDEO_ENABLE_OPENH264=ON` for GNM OFF (8,765,912 B `c3ca4990…`) and GNM ON
   (9,092,056 B `8a3b199b…`). Hook closure is real: `ps4OpenH264HookCompiled` = `55 48 89 e5 b0 01 5d c3`
   (returns true), `createPs4OpenH264DecodeHook` allocates 0x200 bytes and installs the `OpenH264DecodeHook`
   vtable, `WelsCreateDecoder`/`WelsDestroyDecoder` are defined; stub `ps4Ffmpeg*` remains as designed on PS4.
   Canonical `a1b86d9f` (8,561,560 B) is a stub: `ps4OpenH264HookCompiled` = `…31 c0 5d c3` (false),
   `createPs4OpenH264DecodeHook` = null-writer, no Wels symbols. Root cause located: the `ps4-full-package`
   CI job / `build-ps4-full-package.sh` inline CMake configure never fetches OpenH264 nor passes
   `-DDG_VIDEO_ENABLE_OPENH264=ON` / OpenH264 / OpenGNM / shader args (only `build-ps4-gnm.sh` does, and it
   builds smoke binaries). Also documented the string-grep trap: canonical stub ELF still contains
   `DG_VIDEO_ENABLE_OPENH264=ON/OFF` and `OpenH264 v2.6.0 software decode hook` literals, so the gate must
   check hook code bytes, factory stubness and defined Wels symbols (the checker does).
3. **P01-D two-VideoService wiring review + proposal** (`p01d_single_service_wiring.md`): confirmed two
   independent `VideoService` instances (ports `ps4_runtime_ports.cpp:418-490` with presenter/`/app0`/
   `Ps4AudioOutClock`; dead engine copy `runtime_engine.cpp:511-531` created from empty `VideoServiceConfig{}`
   that can never preload), both ticked every frame, zero production `preload()`/`play()` callers
   (`stats.playCalls` stays 0 → canonical `video:` marker unreachable), and `ConvertedBootMediaPlayer`
   (`boot_slice.cpp:1050-1250`) is a metadata + `elapsed += dt` timer that never reads MP4 bytes. Gave a
   concrete single-service design (ports own the service; engine gets `external_video_service` +
   `setExternalVideoService()` and must not double-update; Option A boot-logo play before `engine.start()`
   with movie keys `T_PRERENDER_OP_EN/JP/SC`, or Option B frame-driven boot flow) plus host regression tests.
4. **Audio clock + AAC decode gap review + proposal** (`audio_clock_aac_gap.md`): 84/85 movies carry AAC-LC
   48 kHz stereo (only `T_FAM_RULE_CUTIN.mp4` has none); `Mp4Demuxer` builds but discards `audioSamples`
   and has no audio sample accessor/ASC storage; no AAC decoder exists in the PS4 closure (`host_movie_audio`
   is host-FFmpeg only, `src/audio` has no AAC, `sceAudiodec` M4AAC ABI undocumented → hardware PENDING);
   `Ps4AudioOutClock::submitGrain()` has **no production caller** (only the smoke loop fakes
   `submitGrain(chunk, chunk)`), so `Ps4AudioOutClock` never advances and `VideoPlayer` falls back to wall
   clock after 0.5 s; prepared pack audio elst `media_time=1024` (21.333 ms priming) must be trimmed while
   originals are 0; clock fields are non-atomic for the intended audio-thread feed. Proposed demuxer audio API,
   AAC-LC option A (portable host-testable, verify PCM sha vs `prepared_pack_probe.json`) vs option B
   (`sceAudiodec`, console-PENDING), `MovieAudioSink` interface + `Ps4MovieAudioSink` grain feed, priming trim,
   and verification matrix.
5. **Host real-movie decode test evidence**: `dg_video_ps4_tests.exe` built with host OpenH264 v2.6.0
   (`DG_VIDEO_ENABLE_OPENH264=ON`, `DG_OPENH264_LIBRARY=host/libdg_openh264.a` 624,284 B `00fd1859…`) run
   with `DG_VIDEO_MOVIE_DIR=C:\dgps4-a12\work\bundle_v2\video`: all 23 test groups OK, `ps4_openh264_real_movies`
   PASS 20,945 checks, 85/85 movies, 8,811 frames, 12,180,326,400 RGBA bytes, hash64
   `0x68fbee0717048681`, fps24=75/fps30=10, elapsed 58.9 s (`host_test_real_movies_bundle_v2.log`).

## Findings

* **Confirmed** — canonical p95 candidate ELF `a1b86d9f` (8,561,560 B) contains no compiled decode backend:
  `ps4OpenH264HookCompiled` @0x4b8e10 = `55 48 89 e5 31 c0 5d c3`; `createPs4OpenH264DecodeHook` @0x4b8e20
  = `55 48 89 e5 48 89 f8 48 c7 07 00 00 00 00 5d c3`; `ps4FfmpegHookCompiled` @0x4b8df0 / factory @0x4b8e00
  same stubs; Wels symbols absent; hook-only strings count 0; `no PS4 decode backend available` = 2.
* **Confirmed** — build-script root cause of the stub: CI `ps4-full-package` job (`.github/workflows/build-ps4.yml`
  L662-692) does not run `fetch-openh264-ci.sh`/`install-glslang-ci.sh` and `build-ps4-full-package.sh`
  inline CMake configure (L336-347) omits `-DDG_VIDEO_ENABLE_OPENH264=ON`, `-DDG_OPENH264_INCLUDE_DIR`,
  `-DDG_OPENH264_LIBRARY`, `-DDG_OPENGNM_INCLUDE_DIR`, `-DDG_OPENORBIS_INCLUDE_DIR`, `-DDG_OPENGNM_LIBRARY`,
  `-DDG_PS4_SHADER_DIR`; CMake options live at `src/video/CMakeLists.txt:53-58,176-223` and
  `src/render/CMakeLists.txt:10-17,111-117`.
* **Confirmed** — real OpenH264-enabled PS4 cross-builds work on this tree once those args and the Orbis
  OpenH264 + GNM libs are supplied (two ELFs above, 243/243 ninja steps, logs `ps4_build_gnmoff.log` /
  `ps4_build_gnmon.log`); `DT_NEEDED` unchanged (`libkernel.so libScePad.so libSceAudioOut.so
  libSceUserService.so libSceGnmDriver.so libSceVideoOut.so`).
* **Confirmed** — canonical uniform720 prepared pack (`bundle_v2/video`, manifest sha256 `370f53cf…`) has
  no ctts/B-frames (0 packets pts!=dts), so the agent-8 B-frame hook bug does **not** hit the canonical
  pack; it hits original movie 0 `T_EVENT_010_090.mp4` (1320x600 Main@L3.1, 26 frames, 9/26 pts!=dts,
  elst media_time 1000) and the repo-committed action-policy manifest. Original audio elst media_time is 0
  for all 84 audio tracks; prepared pack trims 1024 samples (AAC priming).
* **Confirmed** — prepared audio PCM sha256 equals original for 81/84 audio tracks; the 3 boot logos
  (movie_68/69/70 = T_PRERENDER_OP_EN/JP/SC) have identical prepared vs identical original lengths
  (1,946,000 frames) but different PCM sha256 (`47bc16eb…` prepared vs `4a828b2f…` original) — transcode
  encoder difference; host tests should use prepared hashes as baseline.
* **Confirmed** — on `a520f1f1` the runtime wiring gaps (D1-D3 in `p01d_single_service_wiring.md`, A1-A5 in
  `audio_clock_aac_gap.md`) mean the product still presents no movie even with a real decode hook: no
  production preload/play, boot logo is a metadata timer, no AAC decode / no `submitGrain` feed. These are
  fixed only when the owner lands the wiring + audio paths (agent-13/agent-47 round 2/owner agent-44), not
  by this helper branch.
* **Console limit (truthful)** — no PS4 hardware was available in this environment: ELF closure is proven by
  cross-build + static/objdump/readelf checks only; actual GNM present, `sceVideoOut`/`sceAudioOut` output,
  OpenH264 runtime decoding and boot-logo display on a PS4 are **PENDING hardware**.

## Changes

All files added on branch `agent-12/help-fix05`; no product sources, workflow or build scripts modified.

* `tools/ps4/fix05/agent12/probe_video_media.py` (82,218 B, sha256 `77e6a98e…`) — deterministic
  original/prepared media probe (`originals` / `prepared` subcommands; ffprobe + ffmpeg framehash/PCM +
  pure-Python MP4 boxes; manifest comparisons; boot-logo checks).
* `tools/ps4/fix05/agent12/check_elf_decode_closure.py` (15,943 B, sha256 `17bbd947…`) — stdlib-only ELF64
  decode-closure gate (`--require-openh264`, `--require-gnm`, `--json-out`).
* `reports/evidence/fix05/agent12/original_movies_probe.json` (1,016,277 B), `original_movies_framehashes.json`
  (370,861 B), `prepared_pack_probe.json` (1,028,923 B), `probe_summary.md` — media parity evidence.
* `reports/evidence/fix05/agent12/elf_closure_check.json`, `elf_closure_summary.json`,
  `canonical_a1b86d9f_{disasm_hooks,needed}.txt`, `elf_openh264_on_gnm{off,on}_*` disasm/symbols/readelf,
  `openh264-orbis-build-info.txt`, `build_gnm_on_elf.sh`, `prepare_gnm.sh`, `ps4_build_gnm{off,on}.log`.
* `reports/evidence/fix05/agent12/p01d_single_service_wiring.md`, `audio_clock_aac_gap.md`,
  `ci_closure_and_archive_notes.md`.
* `reports/evidence/fix05/agent12/host_test_real_movies_bundle_v2.log`, `provenance.json`.
* `reports/helpers/fix05-agent-12.md` (this report).

## Verification

Pinned artifacts: canonical ELF 8,561,560 B sha256 `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`;
GNM OFF+OpenH264 ELF 8,765,912 B `c3ca4990caf3507beed7bdc3c07450618d7de8db9b3b6f503c2c35182756ede3`;
GNM ON+OpenH264 ELF 9,092,056 B `8a3b199b44d062ad45c901a848828d5caa5d237df615eeab492f4c823650f7d4`;
Orbis OpenH264 `libdg_openh264.a` 680,894 B `b6b52ad12010a8a990d556f65f7deb0d43bc0079bab174b837043ed80328aba6`;
host OpenH264 `libdg_openh264.a` 624,284 B `00fd18593a951dd62ed62005c4ed98f235ce972c6cbd62f8693ebed46f015a44`;
OpenH264 v2.6.0 tarball sha256 `7a060916a9fcb63ba51d83a4f2388660c0b58797be547c4fa5c52e8d65660a85`;
prepared uniform720 manifest sha256 `370f53cf05afeefb445bff4fabfd66cf770543409b6f0aab2d7b152254cb3b8f`.

Commands and observed outputs (re-checked on 2027-01-01 in the replacement season):

1. Media probe (previous season, raw JSON + tool hashes recorded in `original_movies_probe.json` /
   `prepared_pack_probe.json`; tool sha256 matches committed `probe_video_media.py` for the prepared run
   `77e6a98e…`, originals run `dac2fcc4…` differs only by the documented summary sort-key fix):
   `python -u tools\ps4\fix05\agent12\probe_video_media.py originals --ffmpeg … --ffprobe … --extracted-manifest … --original-root C:\dgps4-a12\work\fix05_orig_video …`
   and `… prepared --pack-dir C:\dgps4-a12\work\bundle_v2\video …`.
   Results: originals 85 movies / 484,012,981 B / 8,811 decoded frames / 16,916,800 PCM frames, resolutions
   {1320x600:1, 2560x1440:66, 1920x1080:18}, profiles {Main@L3.1:1, Main@L5.0:66, High@L4.2:17, Main@L4.2:1},
   fps {24/1:75, 30/1:10}, audio {AAC-LC 48000 Hz 2 ch:84, none:1}, 0 decode errors; comparisons
   vs_extracted_manifest 4,827/0, vs_committed_extracted_manifest 510/0, vs_prepared_manifest_input
   1,610/0, vs_uniform720_manifest_input 1,695/0. Prepared: 85 movies / 118,386,369 B / 8,811 frames /
   16,916,800 PCM frames; comparisons vs_uniform720_manifest_output 1,695/0, vs_bundle_v2_manifest_lock_fragment
   850/0, vs_originals_decoded_parity 1,014/1 (`T_FAM_RULE_CUTIN.mp4` video_duration_seconds 1.749958333 vs
   1.75), uniform_input_consistency 170/0.
2. Closure checker re-run on the three pinned ELFs:
   `python tools\ps4\fix05\agent12\check_elf_decode_closure.py …cand_a44\out\drunken_goddess.elf …ps4_build_gnmoff\bin\drunken_goddess …ps4_build_gnmon\bin\drunken_goddess --json-out …`
   → canonical: `stub_false` / `stub_null_writer` / Wels False/False, `openh264_ok=False gnm_ok=True`;
   GNM OFF build: `compiled_true` / `real_alloc_0x200` / Wels True/True, `openh264_ok=True gnm_ok=False`;
   GNM ON build: `compiled_true` / `real_alloc_0x200` / Wels True/True, `openh264_ok=True gnm_ok=True`,
   strings `ps4-openh264-software-decode=1`, `OpenH264 decode hook=26`, `OpenH264 decode hook: video track has
   zero size=1`, `WelsCreateDecoder=2`, `/app0/assets/shaders=1`, `ps4 gnm device=44`.
   Negative-control exit codes reproduced: canonical `--require-openh264` → **exit 1**; GNM OFF
   `--require-gnm` → **exit 1**; GNM ON `--require-openh264 --require-gnm` → **exit 0**. The re-run JSON
   (`tool_sha256 17bbd947…`) matches the committed `elf_closure_check.json` byte-for-byte.
3. Host real-movie test re-run:
   `$env:DG_VIDEO_MOVIE_DIR='C:\dgps4-a12\work\bundle_v2\video'; & C:\dgps4-a12\work\fix05_agent12\host_build\bin\dg_video_ps4_tests.exe`
   → `real-movie: movie_00..84 OK`, `real-movies: movies=85 failed_movies=0 fps24=75 fps30=10 frames=8811
   bytes=12180326400 hash64=0x68fbee0717048681 elapsed_ms=77786`, `[ OK ] ps4_openh264_real_movies`,
   23/23 `[ OK ]` groups, `PASS 20945 checks`, exit 0; identical to the committed log (elapsed_ms 58935 in the
   earlier run) — independently reproduced on the same evidence.
4. Evidence provenance: `provenance.json` (schema `dgps4.fix05.agent12.evidence-provenance/2`) lists sha256/bytes
   for all 24 evidence files plus both tools; hashes are of the committed LF-normalized files.

## Handoff / Next steps

* **Owner agent-44**: apply agent-8's B-frame/ctts hook patch (fix05 evidence `fix05_agent8_openh264_bframes.patch`)
  and agent-53's production build-closure patch (`build-ps4-full-package.sh` + workflow + fail-closed
  `check_elf_decode_closure.py --require-openh264 --require-gnm`); verify the rebuilt candidate ELF hash
  differs from stub `a1b86d9f` and passes the gate.
* **Single VideoService wiring (P01-D)**: implement `p01d_single_service_wiring.md` (ports-owned service,
  `external_video_service` injection, real boot-logo playback for EN/JP/SC before the metadata boot slice,
  story movie trigger) with the listed host tests; agent-13 is on the single-VideoService path.
* **Audio/AAC**: implement `audio_clock_aac_gap.md` (demuxer audio sample API, AAC-LC decoder option A on
  host/Orbis, `MovieAudioSink`/`Ps4MovieAudioSink` grain feed to `Ps4AudioOutClock`, 1024-sample priming trim,
  clock thread-safety, movie 51 wall-clock path); agent-47 round 2 / agent-10 are on the audio half.
* **Console-only items remain PENDING hardware**: real PS4 boot-logo/movie decode+present via GNM, `video:`
  runtime marker on device, `sceAudioOut` grain cadence/A-V sync, and `sceAudiodec` ABI if chosen — do not mark
  these PASS from host/cross-build evidence.
* Peer evidence independently corroborated: agent-8 (`agent-8/help-fix05` @2fd9fab4), agent-47
  (`agent-47/help-fix05` @96e2e358), agent-53 root-cause analysis; agent-12 adds the ELF closure proof,
  original/prepared decode manifests, and the P01-D/audio wiring proposals above.

## Round 2 (helper review + concrete fix)

### Summary
Independent defect review of the integrated candidate `50a60f91` found a real
looped-movie A/V defect in the `VideoService::update()` loop-wrap path
(`src/runtime/video_service.cpp`, introduced with the a43 movie-audio path) and
fixed it on this branch, which now contains `50a60f91` merged with the round-1
delivery (merge commit `dc6b4646`; round-2 fix commit is its child).

Defect: on loop wrap with the PS4 audio clock, the device clock timeline stays
monotonic (`Ps4AudioOutClock` counts submitted hardware frames; `VideoPlayer`
computes clip-local time as `masterTime - lap*duration`). `VideoService::update`
restarted the movie PCM source with `movieAudio_.start(0.0)`. At the wrap tick
the clock has already advanced epsilon past the loop boundary, so video shows
local time `epsilon` while the new lap's audio restarts at PCM frame 0 (audio
lags video by epsilon). In addition the previous lap's tail underrun debt
(silence counted by the clock when the AAC track is shorter than the video)
was left in `Ps4AudioOutClock::debtFrames_`; the feeder then repaid it by
dropping 16 PCM frames per 256-frame grain at the head of the new lap, pushing
audio ahead of video. Net effect on lap 2: audio-vs-video offset starts at
`-epsilon` and converges to `+(video_duration - audio_duration)` for the rest
of the lap.

Fix:
* `src/video/ps4_audio_clock.h/.cpp`: add `Ps4AudioOutClock::clearDebt()`
  (clears `debtFrames_` under the writer lock; does not move the device
  timeline, anchors or flags).
* `src/runtime/video_service.cpp` loop-wrap block: restart at
  `player_.positionSeconds()` (the clip-local epsilon) instead of `0.0`, then
  call `ps4AudioClock_.clearDebt()` and `movieAudio_.clearRepayment()`.
* `tools/ps4/fix05/agent12/loop_wrap_debt_regression_test.cpp`: standalone
  host regression compiled from the production `ps4_audio_clock.cpp` +
  `movie_audio_output.cpp` with a deterministic PCM ramp source.

### Changes (round 2, on top of candidate 50a60f91 + round-1 tooling)
* `src/video/ps4_audio_clock.h` (+7): `clearDebt()` declaration + rationale.
* `src/video/ps4_audio_clock.cpp` (+6): `clearDebt()` implementation.
* `src/runtime/video_service.cpp` (+16/-1): loop wrap restarts audio at the
  player's clip-local position and clears clock debt + pending repayment.
* `tools/ps4/fix05/agent12/loop_wrap_debt_regression_test.cpp` (new).
* `reports/evidence/fix05/agent12/round2/loop_wrap_debt_regression.log` (new):
  exact test output.
* `reports/evidence/fix05/agent12/round2/video_service_syntax_check.log` (new).
* `reports/helpers/fix05-agent-12.md`: this Round 2 section.

### Findings (verified)
Scenario in the regression: 48 kHz, 256-frame grains, video duration
47,872 frames (0.997333 s), audio track 45,472 frames (50 ms shorter), wrap
tick detected epsilon = 512 frames (2 grains) past the boundary.
* OLD (restart at 0, keep debt): `debt_at_wrap=2912`; lap-2 content position
  minus clock-local video position = `-512` frames (-10.67 ms) at the first
  grain, growing to `+1872` frames (+39.00 ms) at 0.8 s into lap 2, with 512
  debt frames still to repay (asymptote +2400 frames = +50 ms).
* NEW (restart at local epsilon, clear debt + pending repayment): offset is
  `0` frames on all 150 measured lap-2 grains (0.00..0.00 ms), debt 0,
  hardware timeline still monotonic (`wrap_hw=48384`,
  `hw_after=48384+150*256`), ramp PCM values match the expected positions.
* `clearDebt()` primitive: underrun grain creates 256 debt frames; first full
  grain returns repay=16; `clearDebt()` -> debt 0; next full grain returns
  repay=0; `hardwareFrames` advances by 512 (2 grains) and
  `mediaTimeSeconds` advances by 0.010666667 s, clock still available/playing.
* Direction of the fix matches `VideoPlayer::update()`: at the wrap tick it
  sets `currentMediaTime_ = masterTime - targetLap*duration` and presents that
  clip-local frame; restarting audio at the same local time keeps audio on the
  same frame timeline for the new lap. Explicit `seek()` is unaffected (it
  still calls `player_.seek()` -> `onSeek()`, which zeroes debt, plus
  `clearRepayment()`); `play()` from `Ended` still restarts at 0 with a fresh
  clock epoch.

### Verification
Commands (Git Bash / MinGW g++ 14.2.0, `C:\mingw64\bin\g++.exe`), run in
`C:\dgps4-a12\repo` at this branch:
```
C:\mingw64\bin\g++.exe -std=c++17 -O2 -Wall -Wextra -I src ^
  tools\ps4\fix05\agent12\loop_wrap_debt_regression_test.cpp ^
  src\video\ps4_audio_clock.cpp src\video\movie_audio_output.cpp ^
  -o C:\dgps4-a12\work\loop_wrap_debt_test.exe
C:\dgps4-a12\work\loop_wrap_debt_test.exe
```
Observed (clean compile, no warnings; exit 0):
```
OLD start(0.0)+keepDebt: wrap_hw=48384 eps_frames=512 debt_at_wrap=2912 local=0.010667s | lap2 grains=150 err_frames[min=-512 max=1872 final=1872] (-10.67..39.00 ms) debt_after=512 ramp_ok=1
NEW start(local)+clearDebt: wrap_hw=48384 eps_frames=512 debt_at_wrap=2912 local=0.010667s | lap2 grains=150 err_frames[min=0 max=0 final=0] (0.00..0.00 ms) debt_after=0 ramp_ok=1
clearDebt primitive: debt_after_underrun=256 repay_before=16 debt_after_clear=0 repay_after_clear=0 hw_delta=512 t_delta=0.010666667s available=1 playing=1 -> PASS
RESULT: new_aligned=1 old_broken=1 clearDebt_primitive=1 timeline_monotonic=1 -> PASS
```
Full-output log: `reports/evidence/fix05/agent12/round2/loop_wrap_debt_regression.log`.

`src/runtime/video_service.cpp` syntax/type check against the merged tree
(includes runtime/video_service.h, MovieAudioPlayback::clearRepayment and
Ps4AudioOutClock::clearDebt):
```
C:\mingw64\bin\g++.exe -std=c++17 -fsyntax-only -I src -I src/video -I src/avsync -I src/render -I src/runtime -I src/core -I src/story/include -I src/platform src\runtime\video_service.cpp
```
exit 0 (log: `reports/evidence/fix05/agent12/round2/video_service_syntax_check.log`).

Honest limits of this verification: this RDP has no host OpenH264/FDK-AAC
archives or extracted 85-movie pack, so the full candidate host test build and
a VideoService-level regression test through `MovieAudioPlayback` were NOT run
here. The regression executes the real `Ps4AudioOutClock` +
`MovieAudioGrainFeeder` units and reproduces the exact sequence of calls the
old/new `VideoService::update()` makes; `video_service.cpp` was syntax-checked
only. `MovieAudioPlayback::clearRepayment()` and `start(seconds)` already exist
in the candidate header and were not modified. Console hardware (Orbis GNM
present, `sceAudioOutOutput` cadence, audible loop seam) remains PENDING and is
not claimed PASS.

### Handoff / Next steps
* **Owner agent-44**: cherry-pick the round-2 fix commit (the child of merge
  `dc6b4646` on `agent-12/help-fix05`; only the 3 source files + test +
  evidence/report files change) onto the integrated branch, or merge
  `agent-12/help-fix05`. On a machine with the real FDK-AAC + OpenH264 host
  build, add/run a VideoService-level test with a looped audio movie (e.g.
  prepared movie_68 or any movie with an AAC track shorter than video) to
  confirm the loop wrap offset on real media.
* Console validation remains PENDING: looped movie audible seam and A/V sync
  on PS4 hardware (`sceAudioOutOutput` queue latency also still needs a
  console measurement; the submitted-frames clock is ahead of audible output by
  the queued AudioOut blocks, unchanged by this fix).
