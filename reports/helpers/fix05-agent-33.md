# fix05 — Independent boot-logo presentation review + original-media parity probe (agent-33 helper)

## Summary
Helper slice on `fix05` (owner a44), branch `agent-33/help-fix05` based on
`agent-13/help-fix05` @ `7893746ad158bb0f5d13a1b9cb324adefa2383b0` (a13's single
shared `VideoService` + real OpenH264 boot-logo backend; parent p95 `a520f1f1`).

- **F1 (confirmed defect, fixed here):** at base `7893746a` the real boot logo is
  decoded and uploaded synchronously inside `RuntimeEngine::start()` but is
  **never presented**: `Ps4VideoPresentation::tick()` (the only caller of
  `Ps4VideoPresenter::present()` → renderer beginFrame/draw/endFrame) only runs
  in `Ps4RuntimePorts::stepFrame()` after `start()` returns. Host repro on the
  base commit: `presents=0 movie_draws=0 presentation_ticks=0`, 7/104 checks
  failed; the service stops and destroys the texture before the first pumped
  frame. Fix: a per-tick display hook (`RuntimeEngineConfig::shared_video_tick`)
  wired on PS4 via `Ps4RuntimePorts::tickBootVideo()` to
  `Ps4VideoPresentation::tick(dt, empty overlay)`; after the fix the same test
  passes 126/126 and the real 973-frame EN/JP/SC logos are presented 2433 times
  (one present per boot-logo tick, 0 failed presents) with a bright mid-logo
  frame and the black tail frame on the surface.
- **F2 (confirmed integration gap, owner action):** on the presenter path
  (`makePs4VideoServiceConfig` → `Ps4AudioOutClock`) the real logo has audio, but
  no production `submitGrain` feeder is wired; the clock stalls 0.5 s, the wall
  clock fallback advances ~12 frames at once, so `framesPresented=962`,
  `framesDropped=11` (973/0 with `AudioSyncMode::None`). Needs a10's
  `movie_audio_output.{h,cpp}` feeder/trampoline + a44's FDK-AAC adapter wired
  into `VideoService`/`Ps4AudioOutClock` and enabled in the PS4 build scripts.
- **Original-vs-port parity (host, measured):** all 3 original localized logos
  (EN/JP/SC) and the original action-policy movie `T_EVENT_010_090.mp4`
  (movie_00) probed with FFmpeg 9.1 and decoded through the port's OpenH264 hook:
  64/64 checks pass (`tools/video/fix05_agent33_parity.py`,
  `reports/evidence/fix05/agent33/original_parity.json`).
- **Host clean build from `repo/`:** all 7 relevant suites pass (present 126,
  boot-logo 168, presentation 683, presenter 707, app, engine, real-flow).
- **Console scope:** no Orbis toolchain/hardware on agent-33. PS4-only files
  touched (`ps4_runtime_ports.cpp`, `ps4_entry.cpp`) pass host
  `g++ -std=c++20 -fsyntax-only -DDG_TARGET_PS4=1`; Orbis ELF closure, GNM/VideoOut
  scanout and sceAudioOut playback remain **CONSOLE-PENDING** (details in
  `reports/evidence/fix05/agent33/console_and_closure_audit.md`).

## Findings

### F1 — boot logo decoded synchronously but never presented (base `7893746a`)
Code path confirmed by reading the base source and by host reproduction:
1. `ps4_entry.cpp` sets `engine.config().shared_video_service` and
   `shared_video_preload`, calls `engine.start()` before `facade.pump()`.
2. `RuntimeEngine::Impl::start()` sets `status.running=true` and calls
   `run_boot_to_title()` → `run_boot_slice()`; the 40.54 s logo spans 2432 boot
   ticks executed in that synchronous call.
3. `VideoServiceBootLogoBackend::update()` only called
   `service_->update(dt)`; on end it called `service_->stop()`.
   `Ps4VideoPresentation::tick()` (which calls `presenter_->present()` →
   `renderer.beginFrame/drawMovie/endFrame`) was reachable only from
   `Ps4RuntimePorts::stepFrame()` after `start()` returned.
4. Result: 973 RGBA uploads happened into one presenter texture, 0 frames were
   ever presented; the texture was created and destroyed inside `start()`.
   a13's own test used `MemoryFrameUploader` + `AudioSyncMode::None` and only
   checked `VideoService` upload counts, so it could not observe the missing
   present step.

Host repro on base `7893746a` (`reports/evidence/fix05/agent33/prefix_failing_run.log`,
test `dg_ps4_boot_logo_present_tests`, 64x36 software renderer, real presenter):
```
fake: boot_ticks=109 uploads=10 presents=0 movie_draws=0 ... presentation_ticks=0 presented_ticks=0
real-logo: backend=ps4-openh264-software-decode video=1920x1080 fps=24 frames=973 duration=40.5417
  boot_ticks=2482 uploads=962 presents=0 movie_draws=0 ... presentation_ticks=0 presented_ticks=0
  service_frames=962 service_dropped=11 service_last_frame=972 ends=1 elapsed_ms=43554
  captured_nonblack_pixels=0/2304
dg_ps4_boot_logo_present_tests: 7 failure(s) of 104 checks
```

### F2 — movie audio feeder not wired on the presenter path (real logo)
`makePs4VideoServiceConfig()` selects `AudioSync` `Ps4AudioOutClock`, and the
original logo has `has_audio=true` (AAC-LC 48 kHz stereo). No production
`submitGrain` caller exists yet, so `VideoService` waits 0.5 s on the audio clock
and then falls back to wall clock, jumping ~12 source frames: host stats show
`uploads=framesPresented=962`, `framesDropped=11`, `lastFrameIndex=972` (with
`AudioSyncMode::None` in a13's test: 973/0). Every boot tick still presents, so
13 different source frames are not shown (not a freeze, but a parity loss).
Agent-10 delivered the fix components on `agent-10/help-fix05` @ `c792f3f9`
(thread-safe `Ps4AudioOutClock`, `MovieAudioGrainFeeder`, `MovieAudioRuntimeCallback`
over `Ps4AudioRuntime::openWithCallback`, verified against original PCM goldens);
agent-47 round 2 reports owner snapshot `agent-44/fix05` @ `973c6bec` has an
FDK-AAC wrapper + `Mp4Demuxer` audio but agent-47 D6: PS4 builders/workflow do
not fetch/build/enable/link FDK-AAC and no production feeder caller is wired
(AAC symbols absent from the p95 candidate ELF). Not fixed in this helper
branch because it spans owner/unpushed AAC sources + a10's branch; exact
integration requirements are in Handoff.

### Original-vs-port media parity (host, harness in `tools/video/`)
Commands (FFmpeg 9.1, Python 3.12.10, g++ 14.2.0 MinGW; original files from
`work/fix05_verify/originals` extracted from the original game, never committed):
```
g++ -std=c++17 -O2 -I repo/src -I work/fix05_verify/openh264/codec/api/wels \
    repo/tools/video/fix05_agent33_openh264_probe.cpp \
    work/a33_build/lib/libdg_video.a work/fix05_verify/openh264_host/libdg_openh264.a \
    -lpthread -o work/fix05_verify/fix05_agent33_openh264_probe.exe
python repo/tools/video/fix05_agent33_parity.py \
    --originals C:/dgps4-a33/work/fix05_verify/originals \
    --hook-probe C:/dgps4-a33/work/fix05_verify/fix05_agent33_openh264_probe.exe \
    --out repo/reports/evidence/fix05/agent33/original_parity.json
# -> {"checks": 64, "passed": 64, "failed": 0, "all_ok": true}
```
| movie | bytes | mp4 sha256 | H.264 | frames | audio |
|---|---|---|---|---|---|
| `T_PRERENDER_OP_EN.mp4` | 83,715,183 | `3fa300817f7a11313616ba2a15ac6532c5d9fb3531c2098c23875c90f2882423` | 1920x1080 High yuv420p 24/1 | 973 (40.541667 s) | AAC-LC 48 kHz stereo, PCM 1,946,000 frames sha256 `4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc` |
| `T_PRERENDER_OP_JP.mp4` | 83,685,215 | `d71372d4e483d77fd1582645b803f3b211ab374acb88a4b33c1e3f9bb267ca57` | same | 973 | same PCM sha256 |
| `T_PRERENDER_OP_SC.mp4` | 53,918,832 | `a9d4badb1d4dcdb2698e224b5076de2b89723ca939bb36353a4e62d1b98f8d0a` | same | 973 | same PCM sha256 |
| `T_EVENT_010_090.mp4` (movie_00) | 1,265,876 | `6a3a400293abac597c005ab48116e9380af06002ffadc2f872a149e7b6a6e68d` | 1320x600 H.264 24/1 | 26 (1.083333 s) | AAC-LC 48 kHz stereo, PCM 52,000 frames sha256 `6c723ebf7fe7876c11a4f5b6703c794f060a612ff1c6f816ec2f0ac79ae97a1c` |

Hook vs FFmpeg RGBA (RGBA8, 8,294,400 B/frame, PSNR vs FFmpeg 9.1 decoded frame
with explicit BT.709 limited→full conversion; hook uses the BT.709 matrix):
- EN frame 0 sha256 `32731f4b47885d3b4f95968d17193edda666ec8567b95fa53b07fed603ceb2df`
  (identical to the a13 golden); PSNR 60.36 dB (frame 0), 48.20 dB (frame 480),
  `inf` (frame 972, both black).
- JP frame 0 `7cc89743...` PSNR 60.33/48.19/inf; frame 480 `8f0c0ee3...`;
  frame 972 `d7489c5f...`.
- SC frame 0 `d394675b...` PSNR 60.25/48.16/inf; frame 480 `d12fdaf6...`;
  frame 972 `d7489c5f...`.
- Frame 972 (fade-to-black tail) is RGBA sha256
  `d7489c5f92e95426f405806b89a221d798c8dd31992b20de26caf7a97789fc99` for all
  three locales and identical to FFmpeg's RGBA decode.
- `T_EVENT_010_090.mp4` original carries ctts composition offsets; the hook
  rejects it by documented policy (`composition offsets (B-frame reordering)
  are not supported; the prepared movie pack has none`); the 85-movie runtime
  path uses the canonical uniform720 pack transcoded `-bf 0` (agent-47 F3).

### Clean host build/test from `repo/` (`work/a33_build`)
```
cmake -S repo -B work/a33_build -G Ninja -DDG_BUILD_TESTS=ON \
  -DDG_VIDEO_ENABLE_OPENH264=ON \
  -DDG_OPENH264_INCLUDE_DIR=C:/dgps4-a33/work/fix05_verify/openh264/codec/api/wels \
  -DDG_OPENH264_LIBRARY=C:/dgps4-a33/work/fix05_verify/openh264_host/libdg_openh264.a
cmake --build work/a33_build --target <7 targets> -j 4
```
| suite | result |
|---|---|
| `dg_ps4_boot_logo_present_tests` (new) | PASS checks=126 |
| `dg_ps4_boot_logo_video_tests` (a13) | PASS checks=168 |
| `dg_ps4_video_presentation_tests` | PASS 683 checks, 0 failures |
| `dg_ps4_video_presenter_tests` | PASS 707 checks, 0 failures |
| `dg_ps4_app_tests` | all checks passed |
| `dg_ps4_runtime_engine_tests` | PASS |
| `dg_ps4_runtime_real_flow_tests` | all checks passed |

## Changes
| file | change |
|---|---|
| `src/ps4_app/boot_logo_video_backend.h/.cpp` | New `TickFn = std::function<bool(double, std::string*)>` third constructor argument. When set, `update()` calls `tick_(step, &err)` **instead of** `service_->update(step)` (no double update); on tick failure it calls `service_->stop()`, marks inactive and returns `BootMediaStatus::Failed` with the error; on end-of-stream behavior is unchanged (`service_->stop()` after the final tick already presented the last frame). |
| `src/ps4_app/runtime_engine.h/.cpp` | New `RuntimeEngineConfig::shared_video_tick` (`std::function<bool(double, std::string*)>`), passed as the third argument when `run_boot_to_title()` constructs `VideoServiceBootLogoBackend` for `shared_video_service`. Empty → legacy `service.update(dt)` behavior. |
| `src/ps4_app/ps4_runtime_ports.h/.cpp` (PS4-only) | New `Ps4RuntimePorts::tickBootVideo(double, std::string*)`: calls `impl_->presentation->tick(dt, dg::render::ps4::Ps4VideoOverlayCallback{})` (empty overlay) with the `tick.ok`/`tick.error` mapped to bool+error; falls back to `impl_->video->update(dt)` when no presentation; returns false+error when neither exists. |
| `src/ps4_app/ps4_entry.cpp` (PS4-only) | Sets `engine.config().shared_video_tick` next to `shared_video_preload`, forwarding to `ports.tickBootVideo(dt, err)`. Empty overlay is deliberate: `status.running` is already true inside `start()`, so the ports `overlay_callback` would re-enter `dispatchEntryFlowInput`/`engine.tick` from inside the boot slice. |
| `tests/ps4_app/test_boot_logo_presentation_review.cpp` + `tests/ps4_app/CMakeLists.txt` | New regression test `dg_ps4_boot_logo_present_tests` (two cases: fake pixel-exact hook + real original 1920x1080 EN logo via OpenH264 when `DG_FIX05_LOGO_MP4` is set). Mirrors ps4_entry wiring: Software renderer, `Ps4VideoPresenter`, `makePs4VideoServiceConfig`, `Ps4VideoPresentation`, `RuntimeEngine` with `shared_video_service/shared_video_preload/shared_video_tick`. Asserts every boot-logo tick presents (`presents == tick_calls == movieDraws == presentedTicks == ticks == renderer.frame_index`, `overlayTicks == 0`, `overlayCalls == 0`, 0 failures), fake surface pixels show the last frame inside the fitted movie quad with letterbox clear color, real mid-logo frame 480 has 2304/2304 non-black pixels and media time 20 s, final frame 972 surface is all black, `service.lastFrameIndex == 972`, `framesPresented + framesDropped == 973`, 962 ≤ presented ≤ 973, clean stop (`closedCalls ≥ 1`, 1 texture create/destroy), and 3 post-boot `presentation.tick()` calls still present with the overlay (`overlayTicks == 3`). |
| `tools/video/fix05_agent33_openh264_probe.cpp` | CLI host probe: decodes `<frameIndex>` of an original `.mp4` through `createPs4OpenH264DecodeHook()` and writes RGBA8 for independent comparison. |
| `tools/video/fix05_agent33_parity.py` | Deterministic original-vs-port parity probe: FFmpeg/ffprobe container/PCM/RGBA goldens + hook decode comparison + expected ctts rejection; writes JSON report, exit 0 only if all checks pass. |
| `reports/evidence/fix05/agent33/` | Logs: base failing run, post-fix EN/JP/SC runs, a13 suite with fix, clean build configure/build + 7 clean suite logs, PS4 syntax checks, parity run log + `original_parity.json`, `console_and_closure_audit.md`. |

## Verification
- **Before fix** (base `7893746a`, same test source): `dg_ps4_boot_logo_present_tests`
  exit 1 — 7 failures / 104 checks (`prefix_failing_run.log`).
- **After fix** (host, `work/a13_build` iterating with copied files, then clean
  `work/a33_build` built from `repo/`): `dg_ps4_boot_logo_present_tests` PASS
  126/126 for EN, JP and SC (`postfix_*_run.log`, `clean_dg_ps4_boot_logo_present_tests.log`):
  ```
  fake: boot_ticks=109 uploads=10 presents=60 movie_draws=60 ... presentation_ticks=60 presented_ticks=60
  real-logo: backend=ps4-openh264-software-decode video=1920x1080 fps=24 frames=973 duration=40.5417
    boot_ticks=2482 uploads=962 presents=2433 movie_draws=2433 movie_skips=0 texture_creates=1
    texture_updates=961 texture_destroys=1 closed=1 presentation_ticks=2433 presented_ticks=2433
    service_frames=962 service_dropped=11 service_last_frame=972 wall_updates=2402 audio_updates=31
    fallback_updates=0 ends=1
    mid_frame=480 mid_media_time=20 mid_nonblack_pixels=2304/2304
    final_nonblack_pixels=0/2304
  ```
  (JP/SC identical counts; clean-build elapsed_ms is CPU-contention dependent,
  43.7 s–155 s across runs; all functional counters identical.)
- **No regression on a13's test with fix applied:** `dg_ps4_boot_logo_video_tests`
  PASS 168 checks; real original EN logo decodes/appends 973/973 frames
  (`frame0_rgba_sha256=32731f4b...`, `last_rgba_sha256=d7489c5f...`), with
  `shared_video_tick` unset it still uses `service.update()` and ends at Idle.
- **Clean-build suites:** table above; all pass.
- **PS4-only sources syntax-checked** (`g++ -std=c++20 -fsyntax-only
  -DDG_TARGET_PS4=1` with project include paths): `ps4_runtime_ports.cpp`,
  `ps4_entry.cpp` rc=0 (logs in evidence dir). Not an Orbis compile/link.
- **Parity probe:** 64/64 checks (`original_parity_run.log` /
  `original_parity.json`), values in Findings.
- **Honesty limits:** no PS4 hardware, no Orbis toolchain, no GNM/VideoOut
  scanout, no sceAudioOut device test, no FDK-AAC Orbis link on this RDP. Host
  renderer used is the 64x36 Software backend; presentation is proven through
  `Ps4VideoPresenter::present()` stats and framebuffer readback only.

## Handoff / Next steps
1. **Owner a44 — integrate F1 fix** (or cherry-pick branch `agent-33/help-fix05`):
   files in Changes above; must keep `ps4_entry.cpp` wiring
   `shared_video_tick = [&ports]{ ports.tickBootVideo(dt, err); }` and keep the
   boot tick's overlay **empty**. Do not merge only the test without the backend/
   engine hook (the test fails on base, which is the point).
2. **Owner a44 + agent-10 — wire movie audio (F2)**: merge a10
   `src/video/movie_audio_output.{h,cpp}` (`c792f3f9`) with the owner FDK-AAC
   `Mp4MovieAudioPcmSource` adapter, call `MovieAudioGrainFeeder`/`submitGrain`
   from the real `openWithCallback` audio callback feeding the same
   `Ps4AudioOutClock` used by `VideoService`, enable `DG_VIDEO_ENABLE_AAC` +
   FDK-AAC fetch/build/link in `scripts/ps4/ci/build-ps4-runtime.sh`,
   `scripts/ps4/ci/build-ps4-full-package.sh` and
   `.github/workflows/build-ps4.yml` (recipe on `agent-53/help-fix05` @ `2aa2f9b3`),
   and add an ELF closure check for AAC symbols (p95 candidate had zero). Then
   re-run `dg_ps4_boot_logo_present_tests`: `framesDropped` should become 0 and
   `framesPresented` 973.
3. **Owner a44 — merge OpenH264 build closure** from `agent-53/help-fix05`
   (build scripts/CI/closure guard) so the Orbis ELF provably contains
   `ps4-openh264-software-decode`; `DG_VIDEO_ENABLE_OPENH264` defaults OFF in
   `src/video/CMakeLists.txt`, so script/CI flags are mandatory.
4. **Console verification (PENDING, not done here):** build the Orbis ELF with
   OpenAI/OpenOrbis toolchain, verify `ps4OpenH264HookCompiled`/`WelsCreateDecoder`
   in the ELF, boot on PS4 and confirm the logo appears progressively (not only
   after ~40 s) via VideoOut/GNM capture, then confirm title/movies and audio
   sync with `openWithCallback`. All console items remain PENDING until such a
   run exists.
5. Evidence to reuse: `reports/evidence/fix05/agent33/` (logs, parity JSON,
   audit), `tools/video/fix05_agent33_parity.py` +
   `fix05_agent33_openh264_probe.cpp` (re-runnable on any Windows/host build with
   OpenH264 enabled and originals present in an untracked work dir).
