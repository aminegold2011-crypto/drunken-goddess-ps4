# fix05 — Real PS4 video decode (helper agent-8): OpenH264 decode of original movies, B-frame/ctts fix, and wiring/audio audit

## Summary

Helper work on `fix05` (owner agent-44), based on the current integrated candidate
`origin/agent-2/p95` @ `a520f1f10b4615923f5560f90e2937974afea171` (p93 merged).

I built the p95 OpenH264 v2.6.0 host decoder library and the standalone
`tests/video` project with `DG_VIDEO_ENABLE_OPENH264=ON`, ran the real
`dg::video::createPs4OpenH264DecodeHook()` over the **original** shipping MP4s
(85 movies extracted from the original pak), and compared decoded frames
byte-for-byte with FFmpeg 9.1 (`C:\dgps4-cache\tools\ffmpeg\bin\ffmpeg.exe`).

Concrete outcome:

1. **Bug found and fixed — composition offsets (B-frames) rejected.** The
   pre-patch `ps4_openh264_hook.cpp` (lines 147-156) failed `open()` for any
   sample with `pts != dts`. Original movie 0 `Event/T_EVENT_010_090.mp4`
   (1320x600 Main@L3.1, 26 frames, `ctts` present) therefore could not be
   opened: `OpenH264 decode hook: composition offsets (B-frame reordering) are
   not supported; the prepared movie pack has none`. My patch resolves `ctts`
   into a presentation-order permutation, maps OpenH264's echoed access-unit
   timestamp (`sampleIndex + 1`) back to sample/presentation index, resets the
   decoder at the preceding sync sample in decode order, and marks the decoder
   exhausted when flushed so later forward reads reset from a keyframe.
2. **Added an env-gated original-media host test** (`DG_VIDEO_ORIGINAL_DIR`,
   `ps4_openh264_original_movies` in `tests/video/ps4_backend_tests.cpp` /
   `ps4_test_main.cpp`). The existing real-movie test only scans
   `movie_*.mp4` in `DG_VIDEO_MOVIE_DIR` and hardcodes 1280x720 uniform720
   dimensions, so it cannot validate originals. The new test walks every
   `*.mp4` recursively at native dimensions (including 2560x1440 Main@L5.0,
   non-faststart `T_FAM_RULE_CUTIN.mp4`, and B-frame movie 0), checks open,
   frame 0 / last frame / frame-0 reseek determinism, and fully decodes clips
   <= 60 frames.
3. **All 85 originals decode.** With the patch: 85/85 open OK, 85/85 frame 0
   and 85/85 last frame SHA-256 byte-identical to FFmpeg 9.1 libavcodec;
   `DG_VIDEO_ORIGINAL_DIR=...\Bacchus\Movie dg_video_ps4_tests.exe` -> `PASS
   3106 checks`, `original-movies: movies=85 failed_movies=0
   bframe_movies=1 frames_decoded=1665 elapsed_ms=70117`.
4. **Wiring and audio gaps confirmed on `a520f1f1` (not fixed by this patch;
   owner integration work, see Findings W1-W8).** Boot logo playback is still a
   metadata + elapsed-timer fake; the RuntimeEngine and Ps4RuntimePorts
   `VideoService` instances are separate with zero `preload()`/`play()` callers
   in `src/ps4_app`; and the PS4 path has **no AAC decoder** and **no production
   `Ps4AudioOutClock::submitGrain()` caller**, so movie audio is silent and the
   audio-out clock never advances on device.

Deliverables are on branch `agent-8/help-fix05` under `reports/evidence/fix05/agent8/`
and `tools/video/` (no original media committed). Console/GNM/Orbis execution is
**console-PENDING**; nothing here was run on PS4 hardware or an Orbis build.

## Findings

### F1 — OpenH264 hook rejected B-frame/ctts originals (confirmed bug, fixed)

Pre-patch `src/video/ps4_openh264_hook.cpp` rejected any movie where
`sample.pts != sample.dts`. Original movie 0
`Event/T_EVENT_010_090.mp4` has 26 samples, 2 keyframes, `elst` media_time
1000 ticks at timescale 24000 (1/24 s), display order
`0 2 3 1 5 6 7 4 9 10 11 8 ...` and decode order with B-frames
(sample 0 dts=0 pts=1000; sample 1 dts=1000 pts=4000; ...). Pre-patch decode
probe output: `open_ok=0 error=OpenH264 decode hook: composition offsets
(B-frame reordering) are not supported; the prepared movie pack has none`.

`bframes_test.exe` (raw OpenH264, no hook) showed OpenH264 emits frames in
display order and echoes `uiInBsTimeStamp` set on input access units:
`output[0..] ts=1,3,4,2,...` for inputs 0,1,2,3. The patched hook therefore
sets `uiInBsTimeStamp = sampleIndex + 1`, compares the output sample index
against `displayOrder_[target]`, and returns that frame as presentation index
`target`. The uniform720 prepared pack has no `ctts`, so its permutation is the
identity and pre-existing behavior is unchanged (default tests still pass).

### F2 — Existing real-movie test cannot validate originals (fixed by new test)

`tests/video/ps4_backend_tests.cpp::testPs4OpenH264RealMovies()` only accepts
`movie_*.mp4` directly under `DG_VIDEO_MOVIE_DIR` and asserts
`info.width == 1280u && info.height == 720u` and 1280x720 frame bytes. Original
media filenames are `T_*.mp4` under `Event/`, `Fam/`, `Logo/`, `Player/` and
use 1920x1080, 2560x1440 and 1320x600. Running it unmodified with
`DG_VIDEO_MOVIE_DIR` unset prints
`ps4_openh264_real_movies: skipped (DG_VIDEO_MOVIE_DIR unset)`.

### F3 — Original media decoded parity results (patched hook)

Original extraction manifest (`work\orig_movies\extracted_manifest_full.json`,
sha256 `348cd978cdca73936df6d0d484f702eefa0e830c8e1621f5f63bc58bf9b6c892`):
85 files, 484,012,981 bytes, 354.18329 s total.
Video: 85x h264 — 66x Main@L5.0 2560x1440, 17x High@L4.2 1920x1080,
1x Main@L4.2 1920x1080, 1x Main@L3.1 1320x600; frame rates 75x 24/1, 10x 30/1;
audio: 84x AAC-LC 48000 Hz 2ch, 1 video-only (index 51
`Fam/T_FAM_RULE_CUTIN.mp4`, also the only non-faststart file).

Boot logos (indices 68/69/70, `Logo/T_PRERENDER_OP_EN|JP|SC.mp4`):
1920x1080 High@L4.2, 24/1 fps, 973 frames, 40.541667 s, 33 sync samples, no
`ctts`, AAC-LC 48 kHz stereo (1902 samples). EN size 83,715,183 B, sha256
`3fa300817f7a11313616ba2a15ac6532c5d9fb3531c2098c23875c90f2882423`.

Patched hook, all 85 movies (`all85_results.json`, ffmpeg reference with
`-vf select=eq(n\,0)+eq(n\,<last>) -fps_mode passthrough -f rawvideo -pix_fmt
yuv420p`):

- open OK: 85/85; frame 0 matches ffmpeg SHA-256: 85/85; last frame matches:
  85/85; mismatches: none. Elapsed 48.7 s with 5 worker processes.
- Example hashes (YUV420p, native size):
  - `logo_en` f0 `90b0c9d1645a5287f8a0b91bf69202b697d3c4f699bff20b6091378d662bd21e`,
    f972 `ed1f277d5b8646b70cdec46c2a45f6face4f769862f15d899d570a6da42c3520`
  - `logo_jp` f0 `2c3ecdcb7ff6a7dc360e7d1700354da479f43746d1c9155b7742a2df1e70f85b`
  - `logo_sc` f0 `a61d0f24b356c1f828a1418dee2682fdc7964d8c1757e8c02a0246a08cab6251`
  - `T_EVENT_030_030` (2560x1440, 56 frames) f0
    `1b1f5c096b868d1be9215814077531438b2cc0a51b32329ff43d82eca6a57509`
  - `T_FAM_RULE_CUTIN` (non-faststart, 42 frames, no audio) f0/f1
    `e3ac12fcff9e087e6d3c75b14d0c82bd7fb0a91919b811e15fc3a13ea173997d`
  - `T_EVENT_010_090` (movie 0, B-frames) f0
    `e0a5318664d3fb0d931217afa5063bdea528ce043ad4043e1281bea714448f17`,
    last f25 `4410e2216447b6ad4d4a2ec952a44babb4c9a4509070cfbf1b4f2f609c67a598`.
- Movie 0 full 26-frame check: 25/26 frames byte-identical to FFmpeg; frame 5
  differs by **28 of 1,188,000 bytes** (11 Y, 11 U, 6 V, low values 128-140
  near the bottom edge). FFmpeg frame 5 sha256
  `0749928a5ffe8418d331dd0313cf27e44b14cdeb2e9441de8a621522cba4a020`.
  This is residual OpenH264 2.6.0 vs FFmpeg libavcodec rounding (not a
  reorder error): OpenH264's frame-5 pixels are identical whether reached
  sequentially or by random access, and the other 25 frames plus seek sequence
  `[7,0,25,13,1,24,5]` match. Recorded honestly, not hidden.
- RGBA8 output: `logo_en` frame 0 RGBA8 is 8,294,400 B, alpha 0xFF, but differs
  from `ffmpeg -pix_fmt rgba` (mean abs diff 0.34, max 15 of 255) because the
  hook converts YUV->RGBA with `BT.709 limited` options while ffmpeg uses its
  default conversion. The decoded YUV420p planes are byte-identical; RGBA
  difference is the expected color-conversion policy choice, not a decode error.
- Native frame sizes: 1920x1080 YUV420p 3,110,400 B / RGBA8 8,294,400 B;
  2560x1440 YUV420p 5,529,600 B / RGBA8 14,745,600 B; 1320x600 YUV420p
  1,188,000 B.

### F4 — Wiring gaps on `a520f1f1` (confirmed, NOT changed by this patch)

- **W1 — Boot logo player is metadata + timer only.**
  `src/bootslice/boot_slice.cpp:1295-1363`: `ConvertedBootMediaPlayer::play()`
  verifies `analysis/video/video_inventory.json` and
  `data/config/boot_config.json` records (`payload_present = false`) and sets
  `Playing`; `update()` does `if (dt > 0) elapsed += dt;` and finishes at the
  metadata duration. No MP4 read, no decode, no present, no audio. It is created
  at `boot_slice.cpp:2023` inside `run_boot_slice`, called from
  `RuntimeEngine::Impl::run_boot_to_title` (`src/ps4_app/runtime_engine.cpp:643-698`)
  during `RuntimeEngine::start()`.
- **W2 — RuntimeEngine owns a dead second VideoService.**
  `src/ps4_app/runtime_engine.cpp:512-531` constructs
  `dg::runtime::VideoService(VideoServiceConfig{})` (Auto backend, no uploader,
  no presenter, no audio clock), calls `loadManifest()` and records
  `catalog().size()`; `tick()` only calls `flow_stepper.tick`, and the service is
  never preloaded/played. `teardown_modules()` resets it.
- **W3 — Ps4RuntimePorts VideoService never plays; canonical video marker can
  never fire.** `src/ps4_app/ps4_runtime_ports.cpp:418-490` creates a second
  `VideoService` with `makePs4VideoServiceConfig(*presenter)`
  (`Ps4Decode` + presenter uploader + `Ps4AudioOutClock`), plus a
  `Ps4VideoPresentation`, and loads `/app0/movies/prepared_movies_manifest.json`.
  `stepFrame()` (`ps4_runtime_ports.cpp:576-666`) ticks
  `presentation->tick()` and emits the canonical `video:` marker only when
  `movie != nullptr && stats.playCalls > 0` (line 636). There are **zero**
  `preload()`/`play()` callers for `impl_->video` or `impl_->presentation` in
  `src/ps4_app`, so `stats.playCalls` stays 0 and the gate can never pass on
  device. Same for the P01-D two-VideoService observation: `runtime_engine`
  and `ps4_runtime_ports` each build their own service; only the ports instance
  has a presenter/audio clock.
- **W4 — No movie trigger in the PS4 entry.**
  `src/ps4_app/ps4_entry.cpp` starts `RuntimeEngine` and runs the ports loop
  (`ports overlay callback -> input transitions -> engine.tick(dt) -> engine
  overlay callback -> renderOverlay`); nothing starts the boot logo movie or
  any event/fam/player movie through the ports service. Boot logo ends by
  elapsed time in the boot-slice timer, not by decoded movie end/present.
- **W5 — No AAC decoder and no production AudioOut grain submission on PS4.**
  `src/host_av/CMakeLists.txt` skips `dg_host_av` entirely on PS4
  (`host_movie_audio.cpp` FFmpeg-CLI AAC decode is host-only); there is no AAC
  decode library in the PS4 build sources (`third_party` only has bcdec/stb;
  OpenH264 is video-only). `Ps4AudioOutClock::submitGrain()` is called only
  from tests and `src/render/ps4/ps4_video_smoke_main.cpp`, with **zero**
  production callers in `src/ps4_app`/`src/runtime`. Therefore
  `hardwareFrames()` never advances, `mediaTimeSeconds()` stays at
  `baseSeconds_` on device, and `VideoPlayer`'s audio-stall fallback drops to
  wall time. Movie audio is not decoded, not mixed into the PS4 mixer
  (`Ps4AudioRuntime` has no movie voice path), and would be silent even after
  W1-W4 are wired. This must be fixed for fix05 audio acceptance (a small
  AAC-LC decoder in the PS4 closure + feeding decoded PCM to the mixer and
  `submitGrain(frames, contentFrames)` from the real AudioOut callback/thread,
  or an explicit hardware AAC path if available).
- **W6 — No scaling in the hook.** `ps4_openh264_hook.cpp:120-133` rejects
  requested output dimensions differing from the native stream. Native-size
  output works for all three original resolutions (verified 1320x600,
  1920x1080, 2560x1440); any presenter texture expecting 1280x720 or 1920x1080
  from originals needs a scaler or a native-size presenter/renderer path.
- **W7 — `uniform720` pack vs originals.** The p95 default manifest on this
  branch is the action policy (`1df0c144`) while the shipped bundle uses the
  uniform720 transcoded pack (`370f53cf`); uniform720 is 1280x720
  High@L4.0 without B-frames and is what `testPs4OpenH264RealMovies` was
  written for. The original files require the B-frame fix only for movie 0;
  the other 84 have `pts == dts` (identity mapping).
- **W8 — Console/Orbis status.** This season did not build `libdg_openh264.a`
  for Orbis or relink the PS4 ELF, and did not run on console. The earlier
  par02 finding (canonical ELF built with OpenH264/FFmpeg stubs) still needs
  the owner's Orbis closure rebuild + disassembly of
  `ps4OpenH264HookCompiled`/`createPs4OpenH264DecodeHook` and ELF stub check.
  Host decode success proves the decoder source path is real, not that the PS4
  ELF contains it.

## Changes

All files added on branch `agent-8/help-fix05` (no original media committed):

- `reports/evidence/fix05/agent8/fix05_agent8_openh264_bframes.patch` —
  18,193 B, sha256
  `bc8a9c718b07402f1413503c53f851b10a46257566d3527d504cc096030a6ff6`.
  Applies to `origin/agent-2/p95` @ `a520f1f1` (`git apply --check --reverse`
  exits 0 against the patched worktree). Touches:
  - `src/video/ps4_openh264_hook.cpp`: build `displayOrder_` /
    `sampleDisplay_` from `demux_.videoSamples()` sorted stable by `pts`
    (rejects duplicate pts); require `samples.size() == track.sampleCount`;
    stop rejecting `pts != dts`; set `uiInBsTimeStamp = sampleIndex + 1`; in
    `decodeUntil()` accept the output whose echoed timestamp maps to
    `displayOrder_[target]`; on end-of-stream flush set `exhausted_ = true`
    and map flushed frames the same way; random access maps target -> sample ->
    preceding sync sample; reset `exhausted_` in `resetDecoder()`, clear
    mapping vectors in `close()`/open failure.
  - `src/video/ps4_openh264_hook.h`: updated contract comment (presentation
    order, echoed timestamp mapping, identity for no-ctts pack).
  - `tests/video/ps4_backend_tests.cpp`: add
    `testPs4OpenH264OriginalMovies()` (`DG_VIDEO_ORIGINAL_DIR`, recursive
    `*.mp4`, native dims, frame 0 / last / reseek determinism, full decode for
    `frameCount <= 60`, ctts detection counter, per-movie log line and summary).
  - `tests/video/ps4_test_main.cpp`: declare/register
    `ps4_openh264_original_movies`.
- `reports/evidence/fix05/agent8/host_decode_evidence.json` (47 KB) — compact
  per-movie results for all 85 originals (dimensions, fps, frameCount,
  frameBytes, original sha256/bytes, decoded frame 0/last sha256, ffmpeg match
  flags), patch hash, host build config, OpenH264 host lib hash, extra decode
  checks, host test results after patch, wiring audit W1-W8 and console-pending
  list.
- `tools/video/fix05_agent8_decode_probe.cpp` — standalone host harness
  (`decode_probe <yuv420p|rgba8|nv12> <outDir> <tag> <frames> <path>`) calling
  `createPs4OpenH264DecodeHook()->open()/readFrame()` and dumping raw frames.
- `tools/video/fix05_agent8_original_decode_85.py` — reruns the 85-movie
  probe + ffmpeg reference comparison and writes `results.json`
  (`--manifest`, `--probe`, `--ffmpeg`, `--work-dir`, `--workers`).

Not changed (out of helper patch scope, reported above): boot-slice player
wiring, RuntimeEngine/Ps4RuntimePorts single-service wiring, boot/event movie
triggers, PS4 AAC decode + `submitGrain()` production wiring, Orbis build/ELF.

## Verification

Environment: Windows RDP `C:\dgps4-a8`, `g++.exe (x86_64-posix-seh-rev2, Built
by MinGW-Builds project) 14.2.0` at `C:\mingw64\bin`, CMake + Ninja, FFmpeg 9.1
essentials at `C:\dgps4-cache\tools\ffmpeg\bin\ffmpeg.exe`, p95 worktree
`C:\dgps4-a8\work\p95_review` @ `a520f1f1` (detached).

1. **OpenH264 v2.6.0 host static library** (37 decoder/common sources, pinned
   commit `652bdb7719f30b52b08e506645a7322ff1b2cc6f`):
   `python work\p95_review\scripts\ps4\ci\build_openh264.py --variant host --src work\openh264 --out-dir work\openh264_host --cxx C:/mingw64/bin/g++.exe --ar C:/mingw64/bin/ar.exe --jobs 8`
   -> `work\openh264_host\libdg_openh264.a`, 586,634 B, sha256
   `a3fe5980000321662d3c3baabe3454ca992315cf4fad069473d7c31115fa0c73`.

2. **Standalone host video test build with OpenH264 ON** (no FFmpeg libs):
   `cmake -S work/p95_review/tests/video -B work/fix05_agent8/video_build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DDG_VIDEO_ENABLE_FFMPEG=OFF -DDG_VIDEO_ENABLE_OPENH264=ON -DDG_OPENH264_INCLUDE_DIR=C:/dgps4-a8/work/openh264/codec/api/wels -DDG_OPENH264_LIBRARY=C:/dgps4-a8/work/openh264_host/libdg_openh264.a`
   `cmake --build work\fix05_agent8\video_build --target dg_video_tests dg_video_ps4_tests -j 8`
   -> build OK (hook + tests recompiled after patch).

3. **Probe harness build:**
   `C:\mingw64\bin\g++.exe -std=c++17 -O2 -I work\p95_review\src work\fix05_agent8\decode_probe.cpp work\fix05_agent8\video_build\dg_video\libdg_video.a work\openh264_host\libdg_openh264.a -o work\fix05_agent8\decode_probe.exe`.

4. **Pre-patch failure reproduced:** movie 0 `open_ok=0 error=OpenH264 decode
   hook: composition offsets (B-frame reordering) are not supported; the
   prepared movie pack has none`; movie 1 (`T_EVENT_030_030`, 2560x1440) and
   logo EN opened OK. Post-patch:
   `decode_probe.exe yuv420p work\fix05_agent8\frames ev010 0,1,2,3,4,12,24,25 "<movies>\Event\T_EVENT_010_090.mp4"`
   -> `open_ok=1 backend=ps4-openh264-software-decode width=1320 height=600
   fps=24 frameCount=26 frameBytes=1188000 format=1`, all 8 listed frames
   `ok=1`; sha256 identical to ffmpeg for frames 0,1,2,3,4,12,24,25.

5. **All-85 decode parity:**
   `python work\fix05_agent8\run_all85.py 5` ->
   `SUMMARY {"movies": 85, "open_ok": 85, "open_failed": [], "frame0_matches": 85, "last_matches": 85, "mismatches": [], "elapsed_seconds": 48.7}`
   (ffmpeg reference `-vf "select=eq(n\,0)+eq(n\,<last>)" -fps_mode passthrough
   -f rawvideo -pix_fmt yuv420p`). Full raw results in
   `work\fix05_agent8\all85_results.json`, compact summary in
   `reports/evidence/fix05/agent8/host_decode_evidence.json`.

6. **Movie 0 full 26-frame + random access:**
   `decode_probe.exe yuv420p work\fix05_agent8\frames all_ev010 0,1,...,25 "<...>\Event\T_EVENT_010_090.mp4"`
   vs `ffmpeg -i T_EVENT_010_090.mp4 -fps_mode passthrough -f rawvideo -pix_fmt yuv420p`
   -> 25/26 frames byte-identical, frame 5 28-byte diff (see F3); seek sequence
   `7,0,25,13,1,24,5` deterministic and matching ffmpeg except frame 5's
   residual codec delta.
   `decode_probe.exe yuv420p ... rgba8 logo_en_rgba 0,1 "<...>\Logo\T_PRERENDER_OP_EN.mp4"`
   -> `frame=0 ok=1 bytes=8294400`, alpha 0xFF; YUV frame 0 matched ffmpeg
   byte-for-byte; RGBA differs only by YUV conversion policy (mean 0.34).

7. **Existing host tests unchanged (no media env set):**
   - `work\fix05_agent8\video_build\dg_video_ps4_tests.exe` -> `PASS 1780 checks`
     (new test prints `ps4_openh264_original_movies: skipped (DG_VIDEO_ORIGINAL_DIR unset)`).
   - `work\fix05_agent8\video_build\dg_video_tests.exe` -> `PASS: 1117 checks`.

8. **New original-media test on all 85 originals:**
   `$env:DG_VIDEO_ORIGINAL_DIR='C:\dgps4-a8\work\orig_movies\PUKEY_GODDESS_SHOT_TRICK\Content\Bacchus\Movie'; .\work\fix05_agent8\video_build\dg_video_ps4_tests.exe`
   -> exit 0, elapsed 70.2 s, `[ OK ] ps4_openh264_original_movies`,
   `original-movies: movies=85 failed_movies=0 bframe_movies=1
   frames_decoded=1665 elapsed_ms=70117`, `PASS 3106 checks` (1326 additional
   checks). Log: `work\fix05_agent8\original_movies_test.log`. Spot lines:
   `Event/T_EVENT_010_090.mp4 1320x600 fps=24 frames=26 ... full=0x47b702bb299c8aed OK`,
   `Event/T_EVENT_030_030.mp4 2560x1440 fps=24 frames=56 ... OK`,
   `Logo/T_PRERENDER_OP_EN.mp4 1920x1080 fps=24 frames=973 ... OK`.

9. **Patch integrity:** `git -C work\p95_review apply --check --reverse
   work\fix05_agent8\fix05_agent8_openh264_bframes.patch` -> exit 0; diff stat
   `4 files changed, 262 insertions(+), 39 deletions(-)`.

Not verified / console-PENDING: Orbis OpenH264 lib build, PS4 ELF relink and
stub-symbol disassembly, GNM presenter upload of 1920x1080/2560x1440 frames,
on-console playback timing/performance, PS4 AAC audio decode and AudioOut grain
clock. The uniform720 pack wasn't built on this RDP, so the existing
`DG_VIDEO_MOVIE_DIR` real-movie check was not run here (agent-12 verified the
uniform720 pack on their RDP; my default-build run skipped it as expected).

## Handoff / Next steps

- **Owner agent-44:** apply
  `reports/evidence/fix05/agent8/fix05_agent8_openh264_bframes.patch` on the
  fix05 branch (`git apply` from repo root; it applies on `a520f1f1`). Re-run
  `cmake --build ... --target dg_video_ps4_tests` default (expect `PASS 1780
  checks`) and with `DG_VIDEO_ORIGINAL_DIR=<extracted 85 originals>` (expect
  `PASS 3106 checks`, `movies=85 failed_movies=0 bframe_movies=1`).
- **Wiring fix (owner, integrates with agent-12's P01-D review):** stop using
  `ConvertedBootMediaPlayer` as the real device logo player. Either make the
  ports `VideoService` + `Ps4VideoPresentation` the single instance shared with
  RuntimeEngine, or trigger `ports.presentation->preload("T_PRERENDER_OP_<lang>")`
  + `video->play()` at boot-logo entry and drive `tick()` from the real GNM
  frame loop so decode/upload/present happens on device; remove/neutralize the
  dead second service in `runtime_engine.cpp:512-531`. The ports `video:` marker
  requires `stats.playCalls > 0` and presented frames (ps4_runtime_ports.cpp:636).
- **Audio (owner/PS4 build):** add an AAC-LC decoder to the PS4 closure (or an
  approved platform decoder) and wire decoded movie PCM into the PS4 mixer plus
  `submitGrain(frames, contentFrames)` from the real AudioOut path; until then
  `Ps4AudioOutClock` never advances and audio-bearing movies are silent. Verify
  with a produced audio hash/duration check on the original logo (AAC-LC 48 kHz
  stereo, 40.576 s audio track vs 40.541667 s video).
- **Orbis closure:** rebuild `libdg_openh264.a --variant orbis`, relink the PS4
  ELF with `DG_VIDEO_ENABLE_OPENH264=ON`, disassemble
  `ps4OpenH264HookCompiled`/`createPs4OpenH264DecodeHook` to prove the stub
  pattern is gone, and record the ELF hash. Host evidence here is necessary but
  not sufficient for "real decode backend in PS4 build closure".
- **Residual codec delta:** document the movie-0 frame-5 28-byte OpenH264 vs
  FFmpeg difference in the fix05 report; it is tiny and non-reordering, and
  frame-5 output is deterministic. If pixel-exact FFmpeg parity is required on
  device, the FFmpeg backend or a tolerance note is needed.
