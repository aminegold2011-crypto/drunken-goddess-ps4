# fix05 agent-33 — console / build-closure audit (branch `agent-33/help-fix05` @ base `7893746a`)

Scope: independent review of what is provable on this Windows host (no OpenOrbis toolchain
and no PS4 hardware on agent-33). Every item is labelled CONFIRMED (host evidence in this
directory) or CONSOLE-PENDING (cannot be executed here).

## 1. Video decode backend compiled into the host test build — CONFIRMED
- `work/a33_build` configured with `-DDG_BUILD_TESTS=ON -DDG_VIDEO_ENABLE_OPENH264=ON
  -DDG_OPENH264_INCLUDE_DIR=.../openh264/codec/api/wels
  -DDG_OPENH264_LIBRARY=.../openh264_host/libdg_openh264.a` (configure log committed).
- `tools/video/fix05_agent33_openh264_probe.cpp` linked against `libdg_video.a` +
  `libdg_openh264.a` prints `open_h264_hook_compiled=1` and
  `backend=ps4-openh264-software-decode 1920x1080 fps=24.000000 frames=973 dur=40.541667`.
- The host tests (`dg_ps4_boot_logo_present_tests`, `dg_ps4_boot_logo_video_tests`) decode
  the original 1920x1080 EN/JP/SC logos through this hook (973 frames / 40.5417 s each).
- Residual host-side fact: `src/video/CMakeLists.txt` declares
  `option(DG_VIDEO_ENABLE_OPENH264 ... OFF)`; a default configure builds the fail-closed
  hook. The build scripts/CI closure patch is on `agent-53/help-fix05` (not yet merged into
  `agent-33`/owner branch).

## 2. PS4-only sources touched by the F1 fix — HOST SYNTAX-CHECKED
- `src/ps4_app/ps4_runtime_ports.cpp` and `src/ps4_app/ps4_entry.cpp` are compiled only for
  `DG_TARGET_PS4` and are not part of any host library/test target.
- Both pass `g++ -std=c++20 -fsyntax-only -DDG_TARGET_PS4=1` with the project include paths
  on this host (logs `syntax_check_ps4_runtime_ports.cpp.log`,
  `syntax_check_ps4_entry.cpp.log`). This proves the new `tickBootVideo` declaration,
  definition, call to `Ps4VideoPresentation::tick(dt, Ps4VideoOverlayCallback{})`
  and the `engine.config().shared_video_tick` lambda compile against the real headers.
- It is NOT an Orbis compile/link and does NOT exercise any `orbis/VideoOut.h` /
  `sceAudioOut` / GNM code path.

## 3. Boot presentation path (F1) — host-equivalent CONFIRMED, console PENDING
- `RuntimeEngine::start()` sets `running=true` then runs `run_boot_to_title()` ->
  `run_boot_slice()` synchronously before `RuntimeFacade::pump()` /
  `Ps4RuntimePorts::stepFrame()` ever run.
- Before the fix the shared `VideoServiceBootLogoBackend` only called
  `VideoService::update(dt)` and `stop()`; `Ps4VideoPresentation::tick()` was the only
  caller of `Ps4VideoPresenter::present()` and was reachable only after `start()`.
  Host repro on base `7893746a`: 0 presents, 0 movie draws, 0 presentation ticks, texture
  destroyed before first pumped frame (`prefix_failing_run.log`, 7/104 checks failed).
- After the fix (`RuntimeEngineConfig::shared_video_tick` -> `ps4_entry.cpp` ->
  `Ps4RuntimePorts::tickBootVideo` -> `presentation->tick(dt, empty overlay)`), every
  boot-logo tick advances the shared service and calls the unified presenter once:
  fake decode 10 uploads / 60 presents / 60 draws; original EN/JP/SC logo 962 uploads /
  2433 presents / 2433 movie draws / 0 failed presents / 0 overlays; mid-logo frame 480
  non-black 2304/2304 surface pixels; final frame 972 all-black (`postfix_*_run.log`).
- Empty overlay is required: the ports `overlay_callback` invokes `engine.tick()`/input
  dispatch and must not be re-entered from inside `start()`.
- On PS4 the same calls go through `Ps4VideoPresentation::tick` -> `Ps4VideoPresenter::present`
  -> renderer backend; whether frames reach the GNM/VideoOut scanout on hardware is
  CONSOLE-PENDING (not runnable here).

## 4. Audio path (F2) — integration gap, owner action required
- On the presenter path (`makePs4VideoServiceConfig` -> `AudioSync` `Ps4AudioOutClock`)
  the original logo declares audio (`hasAudio=true`) so `VideoService` waits on the audio
  clock. No production `submitGrain` feeder / `MovieAudioGrainFeeder` /
  `Ps4AudioRuntime::openWithCallback` caller exists in this tree, so the clock stalls for
  the 0.5 s guard and the wall-clock fallback advances ~12 source frames at once:
  host evidence `uploads=962` (`framesPresented=962`, `framesDropped=11`,
  `lastFrameIndex=972`) vs `973/0` with `AudioSyncMode::None` (a13 test). No frames are
  lost on screen because every boot tick still presents, but 11 source frames were skipped.
- Agent-10 delivered `src/video/movie_audio_output.{h,cpp}` (thread-safe
  `Ps4AudioOutClock`, `MovieAudioGrainFeeder`, callback trampoline) on
  `agent-10/help-fix05` @ `c792f3f9`, verified on original logo/movie0 PCM goldens
  (`4a828b2f...` 1,946,000 frames; `6c723ebf...` 52,000 frames).
- Owner snapshot `agent-44/fix05` @ `973c6bec` (not pushed to origin; verified by agent-47
  round 2) contains an FDK-AAC v2.0.3 wrapper + `Mp4Demuxer` audio; agent-47 D6 reports the
  PS4 build scripts/workflow do not build/enable/link FDK-AAC and no production
  `MovieAudioPcmSource` / `MovieAudioGrainFeeder` caller is wired yet.
- Required owner integration: merge agent-10 feeder + owner AAC/demuxer, call
  `submitGrain` from the real audio-out callback, enable `DG_VIDEO_ENABLE_AAC` in
  `build-ps4-runtime.sh` / `build-ps4-full-package.sh` / `.github/workflows/build-ps4.yml`,
  and add the ELF closure guard for AAC symbols (agent-53 round-2 recipe).

## 5. Original movie parity — CONFIRMED on host (see `original_parity.json`)
- Originals probed with FFmpeg/ffprobe and decoded with the port's OpenH264 hook
  (`tools/video/fix05_agent33_openh264_probe.cpp`, `tools/video/fix05_agent33_parity.py`).
- EN/JP/SC logo MP4 sha256 `3fa30081...`, `d71372d4...`, `a9d4badb...`; 1920x1080 H.264
  High yuv420p 24 fps 973 frames 40.541667 s AAC-LC 48 kHz stereo; decoded PCM 1,946,000
  frames sha256 `4a828b2f...` (same audio for all 3 locales).
- Hook frame 0 EN RGBA sha256 `32731f4b...` = agent-13 golden; PSNR vs FFmpeg BT.709
  limited 60.36 dB (frame 0), 48.20 dB (frame 480); tail frame 972 black RGBA sha256
  `d7489c5f...` identical to FFmpeg.
- Action-policy original `T_EVENT_010_090.mp4` (movie_00): 1320x600 26 frames AAC PCM
  52,000 frames sha256 `6c723ebf...`; original carries ctts composition offsets and the
  hook rejects it by documented policy (canonical uniform720 pack is transcoded `-bf 0`).

## 6. Residual console blockers (truthful status)
- Orbis compile/link of `drunken_goddess.elf` with OpenH264 and `DG_TARGET_PS4` files ->
  CONSOLE-PENDING (no Orbis toolchain installed on agent-33; build scripts/ELF closure
  changes live on agent-53's branch).
- GNM/VideoOut scanout of the boot logo and movie frames -> CONSOLE-PENDING.
- sceAudioOut playback via `openWithCallback` + A/V-sync lock -> CONSOLE-PENDING
  (host PCM/sync tests on agent-10 branch only; F2 above).
- FDK-AAC linked into the PS4 ELF (zero AAC symbols in the p95 candidate ELF per a53) ->
  owner/CI action, CONSOLE-PENDING.
