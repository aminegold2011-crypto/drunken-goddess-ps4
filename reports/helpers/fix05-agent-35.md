# fix05 — Boot OP live skip parity (agent-35 helper)

## Summary

Branch `agent-35/help-fix05` (base `50a60f91`, a2 integration tip; owner a44's
`agent-44/fix05` has no newer pushed tip as of 07:00Z, so the change is a
self-contained 1-commit diff against `50a60f91` that also applies on the
`50a60f91 + a39 6dc34488` routing candidate).

- **Confirmed parity defect on `50a60f91`:** the recovered BootFlow
  `LogoState::handle_event` (`src/gameplay/boot_sequence.cpp`) already
  implements the original OP-skip semantics (`min_input_seconds` gate ->
  `ignored_inputs`; else `logo_skips++`, `media->stop()`,
  `complete_and_route(sm, "skipped")`), but **nothing ever injected a live
  input during the synchronous boot slice**. `run_boot_slice` only
  auto-pushed `kConfirm` at LanguageSelect, so the port always played the full
  40.541667 s OP (2433 logo ticks, 2482 total ticks) regardless of pad input.
  In the original game the OP has a visible Skip button
  (`WB_Boot/Root/SkipButton`, `BCS_SkipButton`) and a click skips it (p49
  capture: click at t_ms 61857 -> title at t_ms 63886, ~2.03 s fade-out).
- **Fix:** added an optional live skip probe seam
  `BootSliceOptions::logo_skip_requested` polled once per tick **only** while
  `machine.top_name()==boot::states::kLogo && ctx.phase==BootPhase::Logo`;
  when it returns true the slice queues `kConfirm` on that tick so the
  existing recovered LogoState skip path runs. Forwarded through
  `RuntimeEngineConfig::boot_logo_skip_requested` and wired in `ps4_entry.cpp`
  to `Ps4RuntimePorts::pollBootSkipRequest()`, which samples the live
  DualShock 4 once per logo tick and reports a fresh (`just_pressed`)
  Confirm/Cancel edge (`bootLogoSkipRequested`). Replay input is never polled
  so `--replay` frame alignment is unchanged; with no probe the baseline trace
  is bit-identical (same ticks, trace text/hash).
- **Host verification:** new `dg_ps4_boot_logo_skip_tests` PASS 152 checks
  (headless BootFlow seam + `RuntimeEngine` over a fake PS4 decode hook +
  **real original EN logo** through OpenH264 2.6.0 / FDK-AAC 2.0.3 with a
  skip at 1.5 s). Full host CTest on the same build:
  **205/205 tests passed** (OpenH264 ON, FDK-AAC ON, FFmpeg OFF; selected
  14-suite regression also PASS). PS4-only files pass host
  `g++ -std=c++20 -fsyntax-only -DDG_TARGET_PS4=1`.
- **Honest scope:** this makes the OP **live-skippable** with the recovered
  gate/route/counters. It does **not** draw the SkipButton graphical overlay
  during synchronous boot, does not implement a mouse pointer click, routes
  immediately (no ~2 s fade-out), and does not touch the Notice phase
  (agent-19). PS4 console execution is **PENDING** (no Orbis toolchain or
  hardware on this RDP).

## Findings

### Original game evidence (exe + UMG + p49 capture; see
`reports/evidence/fix05/agent35/original_skip_evidence.md`)

- `BCS_BootNoticeWidget::BeginLogoMovie` `0x144e48530` starts the localized
  logo movie and calls `BCS_SkipButton::SetSkipAvailable(true)` when
  `SkipButton` `[this+0x330]` exists; `HandleLogoMovieEndReached`
  `0x144e48af0` -> `0x144e48770` invokes `OnLogoMovieFinished(bSkipped)`;
  `GetLocalizedLogoMovie` `0x144e488c0` picks JP/EN/SC (`zh-Hans`/`zh-CN`/
  `zh-SG` path).
- `BCS_SkipButton::HandleButtonClicked` `0x144e59d40` (43 B) calls
  `RequestSkip` `0x144e5b990` (343 B, `0x144e59d60: call 0x144e5b990`):
  availability guard `[this+0x710]`, one-shot guard `[this+0x712]`, removes
  delegates at `[this+0x330]`, `0x144c98020(this+0x348, 0)`. `ResetSkip`
  `0x144e5baf0` clears `[0x712]`; `SetSkipAvailable` `0x144e5bca0` sets
  `[0x710]` and toggles `[0x358]` visibility. `BCS_SkipButton` has 0 UMG
  functions (all native).
- `analysis/ui/layouts/widgets/Bacchus/Art/UI/Boot/WB_Boot.json`:
  `Root/SkipButton` = `WB_Common_SkipButton_C`, CanvasPanelSlot anchors
  min=max `(1,1)` offsets -54,-24,220,60, alignment `(1,1)`, z_order 100,
  Visible. `WB_Common_SkipButton.json`: 220x60 Button, label key
  `D651668342C85F92565DEB8F88AE0DA8` text "スキップ" (key absent from `data/`).
- `analysis/rev/captures/p49/boot_title/trace.jsonl`: `04b_boot_video_card`
  shot t_ms 61333 (note: "Boot video card ... with Skip button"); mouse click
  `x=878,y=514` on 960x540 at t_ms 61408/input 61857; title first poll t_ms
  62696 mad 24.881, title reached t_ms 63886 mad 1.399 (2029 ms after click).
  Visual frames: skip rect non-black on 514/3300 splash/OP frames, absent in
  legal notice (18/3300) and language select (0).

### Port state on base `50a60f91`

- `LogoState::handle_event` (`boot_sequence.cpp:1010-1025`) handles
  `kConfirm`/`kCancel`: before `min_input_seconds` (0.5 s in
  `data/config/boot_config.json` -> 30 fixed 60 Hz ticks) it records
  `ignored`/`before_min_input` and increments `ignored_inputs`; otherwise it
  increments `logo_skips`, records `skip`/`input`, calls `media->stop()`, then
  `complete_and_route(sm,"skipped")` (simulated by
  `ConvertedBootMediaPlayer`/`VideoServiceBootLogoBackend`), saves
  `has_played_boot_flow` and routes to LanguageSelect/Title.
- `run_boot_slice` loop (`boot_slice.cpp:2245-2279`) only injected `kConfirm`
  at LanguageSelect; `LogoState` never received a live event. Reproduced by
  the baseline run: ticks=2482, `logo_skips=0`, `ignored_inputs=0`,
  `logo_finished=true`, trace hash `f476557f2ade1144`.
- `RuntimeEngineConfig` had `shared_video_service`/`shared_video_preload`/
  `shared_video_tick` but no live input hook; `ps4_entry.cpp` runs
  `RuntimeEngine::start()` (synchronous boot slice) before `facade.pump()`, so
  `stepFrame()` input polling never ran during the logo.

## Changes

All edits are on `agent-35/help-fix05` (one commit on top of `50a60f91`):

- `src/bootslice/boot_slice.h` — `#include <functional>`; new
  `BootSliceOptions::logo_skip_requested` (`std::function<bool()>`); new
  `BootSliceResult::{notice_skips, logo_skips, ignored_inputs}` counters
  (default 0).
- `src/bootslice/boot_slice.cpp` — poll `options.logo_skip_requested` once per
  loop tick only when `machine.top_name()==boot::states::kLogo &&
  ctx.phase==BootPhase::Logo`; on true push `boot::boot_events::kConfirm`;
  copy the three BootContext counters into the result. No polling in
  Checks/Loading/Notice/LanguageSelect/Title.
- `src/ps4_app/boot_logo_video_backend.h/.cpp` — declare/define
  `bool bootLogoSkipRequested(const dg::input::FrameState&)`: true iff
  Confirm or Cancel `just_pressed` (held buttons / other actions false).
- `src/ps4_app/runtime_engine.h/.cpp` — `RuntimeEngineConfig::boot_logo_skip_requested`
  forwarded to `options.logo_skip_requested` in `run_boot_to_title()`;
  `RuntimeEngineStatus::{boot_logo_skips, boot_notice_skips,
  boot_ignored_inputs}` populated from the boot result.
- `src/ps4_app/ps4_runtime_ports.h/.cpp` — new
  `Ps4RuntimePorts::pollBootSkipRequest()`: returns false without polling when
  no input or replay input (`impl_->input_is_replay`); otherwise
  `impl_->input->poll()`, increments `input_polls` / `input_fresh_frames`,
  returns `bootLogoSkipRequested(impl_->input->state())` and logs
  `boot logo skip requested by pad action=confirm|cancel`.
- `src/ps4_app/ps4_entry.cpp` — wires
  `engine.config().boot_logo_skip_requested = [&ports]{ return
  ports.pollBootSkipRequest(); };` beside the `shared_video_*` callbacks.
- `tests/ps4_app/test_boot_logo_skip_review.cpp` (new) +
  `tests/ps4_app/CMakeLists.txt` — new host test target
  `dg_ps4_boot_logo_skip_tests` (C++17, `-Wall -Wextra -Wpedantic -Werror`),
  registered with CTest on host.
- `reports/evidence/fix05/agent35/` — `original_skip_evidence.md`,
  `ps4_only_syntax_check.md`, `skip_tests_output.txt`,
  `ctest_selected.log`, `ctest_full_host.log`.

No original media, binaries, or secrets are committed. No change to main.

## Verification

Build (host, MinGW g++ 14.2.0, CMake 3.31.6, Ninja; same pinned libs as a2):

```powershell
# libs built from repo scripts/ps4/ci/fetch_* + build_*.py
# libdg_openh264.a 586634 B sha256 a3fe5980000321662d3c3baabe3454ca992315cf4fad069473d7c31115fa0c73
# libdg_aac.a      1241074 B sha256 0e28f4d5e7c3b96d1f4c2c5711f9449bcdad4d384961897ca4a7a973695ffb2e
cmake -S repo -B work/a35-build -G Ninja -DCMAKE_BUILD_TYPE=Release ^
  -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DDG_BUILD_TESTS=ON ^
  -DDG_VIDEO_ENABLE_FFMPEG=OFF -DDG_VIDEO_ENABLE_OPENH264=ON ^
  -DDG_OPENH264_INCLUDE_DIR=.../openh264-2.6.0/codec/api/wels ^
  -DDG_OPENH264_LIBRARY=.../libdg_openh264.a ^
  -DDG_VIDEO_ENABLE_AAC=ON -DDG_AAC_INCLUDE_DIR=.../fdk-aac-2.0.3 ^
  -DDG_AAC_LIBRARY=.../libdg_aac.a
cmake --build work/a35-build -j 8            # 397/397 targets
```

New test (env selects the original extracted logo; default cache path is
auto-detected):

```text
$ DG_VIDEO_ORIGINAL_DIR=C:/dgps4-cache/analysis/video/PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Movie \
  work/a35-build/bin/dg_ps4_boot_logo_skip_tests.exe
[test] bootLogoSkipRequested maps fresh Confirm/Cancel edges
[test] headless BootFlow logo skip seam (min-input gate, trace, early title)
skip-parity: baseline ticks=2482 false_probe_polls=2433 trace_hash=f476557f2ade1144
skip-parity: early skip polls=31 ignored=30 logo_skips=1 ticks=80 play_tick=48 skip_tick=79 trace_hash=e89e498733ee0623
skip-parity: skip@poll60 polls=60 ticks=109 logo_skips=1 trace_hash=0100f582fc46138f
[test] RuntimeEngine boot_logo_skip_requested over shared VideoService (fake PS4 decode hook)
skip-parity: engine baseline_ticks=109 skipped_ticks=89 probes=40 frames_presented=7 last_frame=6 ends=0 logo_skips=1
[test] real original boot logo skip through OpenH264 VideoService + RuntimeEngine
real-logo-skip: backend=ps4-openh264-software-decode probes=90 boot_ticks=139 presented=36 last_frame=35 ends=0 logo_skips=1
dg_ps4_boot_logo_skip_tests: PASS checks=152
```

What the 152 checks prove:

1. `bootLogoSkipRequested`: fresh Confirm/Cancel edge true; held-only and all
   other fresh actions false.
2. Headless baseline without probe: ticks=2482, `logo_skips=0`,
   `ignored_inputs=0`, `notice_skips=0`, `logo_finished=true`, trace hash
   `f476557f2ade1144`.
3. Probe that always returns false: polled exactly **2433** times (the logo
   duration 40.541667 s * 60 = 2433 ticks only; not during the remaining 49
   notice/language/title ticks), ticks=2482 and trace text/hash identical to
   baseline — the seam is inert unless triggered.
4. Probe that always returns true: 30 presses rejected by the 0.5 s gate
   (`ignored_inputs=30`, 30 `ignored` trace entries), 31st poll skips;
   `logo_skips=1`, `logo_finished=false`, trace `skip`/`complete_flow("skipped")`,
   play_media tick 48 -> skip tick 79 (31 ticks, >= 30), ticks=80 vs 2482,
   language select confirmation and title still reached.
5. Probe firing on the 60th logo tick: 60 polls, ticks=109, `logo_skips=1`,
   `ignored_inputs=0`, title reached, labels resolved.
6. `RuntimeEngine` + `VideoService` + fake PS4 decode hook (10 frames @ 10 fps
   = 1.0 s): baseline ticks=109, ends=1, framesPresented=10, lastFrame=9;
   always-false probe identical; skip at probe 40 (~0.67 s, past 0.5 s gate):
   ticks=89, `boot_logo_skips=1`, `boot_ignored_inputs=0`, framesPresented=7,
   lastFrame=6, ends=0, service Idle, video service not double-ticked.
7. **Real original EN logo** (`T_PRERENDER_OP_EN.mp4`, 1920x1080, 973 frames,
   24 fps, 40.541667 s) through OpenH264 `ps4-openh264-software-decode` +
   FDK-AAC-capable build: skip at probe 90 (1.5 s): `boot_ticks=139` (vs 2482
   full run), presented=36, lastFrame=35, ends=0, `logo_skips=1`, reached
   title, service Idle, decoder closed.

Regressions on the same host build (`work/a35-build`):

- Selected 14 suites (`ctest --output-on-failure -R ...`): **14/14 passed**
  (`dg_ps4_boot_logo_skip_tests` 2.42 s, `dg_ps4_boot_logo_video_tests` 37.32 s,
  `dg_ps4_boot_logo_present_tests` 38.06 s, `dg_boot_slice_tests` 4.24 s,
  `dg_boot_sequence_tests`, `dg_ps4_runtime_engine_tests`,
  `dg_runtime_tests`, `dg_video_ps4_tests`, `dg_ps4_video_presentation_tests`,
  `dg_movie_audio_tests`, `dg_movie_audio_source_tests`,
  `dg_movie_audio_runtime_tests`, `dg_movie_audio_playback_tests`,
  `dg_video_tests`). Log: `reports/evidence/fix05/agent35/ctest_selected.log`.
- Full host CTest after building all 397 targets:
  `100% tests passed, 0 tests failed out of 205` (96.64 s wall at `-j 4`;
  `dg_ps4_boot_logo_skip_tests` #191 Passed; `dg_video_ps4_tests` #105 Passed).
  Log: `reports/evidence/fix05/agent35/ctest_full_host.log`.
- PS4-only sources host syntax-only (not an Orbis build, see
  `reports/evidence/fix05/agent35/ps4_only_syntax_check.md`):
  `g++ -std=c++20 -fsyntax-only -DDG_TARGET_PS4=1 ... src/ps4_app/ps4_entry.cpp`
  EXIT=0 and same for `src/ps4_app/ps4_runtime_ports.cpp` (with `-Isrc`,
  `-Isrc/video`, all `src/**/include`) EXIT=0.

Original-vs-port skip comparison:

| Aspect | Original (exe/capture) | Port after this fix |
| --- | --- | --- |
| Skip trigger | `WB_Boot/Root/SkipButton` click -> `BCS_SkipButton::RequestSkip` `0x144e5b990` -> `OnLogoMovieFinished(bSkipped=true)` | fresh pad Confirm/Cancel edge during LogoState -> `kConfirm` -> recovered `LogoState` skip branch |
| Availability | during logo only (`BeginLogoMovie` -> `SetSkipAvailable(true)`, end -> false) | probe only polled while `top==kLogo && phase==Logo`, stops after route |
| Min input gate | `MinInputTime` property in `BCS_BootNoticeWidget` (0.5 s port config; 30 ignored presses measured) | `min_input_seconds=0.5`: 30 ignored, 31st skips |
| Repeated clicks | one-shot `[0x712]` guard in `RequestSkip` | one event routed, probe polling stops when logo exits; trace 1 `skip` |
| Effect | stops OP, saves boot flow, title after ~2.03 s fade (`OnFinishFadeOut`) | `media->stop()`/VideoService stop, save flag, routes to language select/title next tick (no 2 s fade) |
| Visible button | 220x60 "スキップ" top-right overlay present on splash/OP (514/3300 frames) | **not drawn** (residual gap) |

## Handoff / Next steps

- **Owner a44 integration:** cherry-pick the single commit on
  `agent-35/help-fix05` (parent `50a60f91`). Files: `boot_slice.{h,cpp}`,
  `runtime_engine.{h,cpp}`, `boot_logo_video_backend.{h,cpp}`,
  `ps4_runtime_ports.{h,cpp}`, `ps4_entry.cpp`,
  `tests/ps4_app/test_boot_logo_skip_review.cpp`, `tests/ps4_app/CMakeLists.txt`,
  plus `reports/helpers/fix05-agent-35.md` and
  `reports/evidence/fix05/agent35/*`. Expected conflict only in
  `tests/ps4_app/CMakeLists.txt` if a39/a43 test targets land in the same
  region; keep both blocks.
- **SkipButton overlay follow-up (not done):** to match the original visible
  Skip button (`WB_Boot/Root/SkipButton`, `WB_Common_SkipButton`, label
  "スキップ", key `D651668342C85F92565DEB8F88AE0DA8` missing from committed loc
  tables) during the synchronous boot slice, a boot-safe overlay draw path is
  needed in `tickBootVideo`/`Ps4VideoPresentation` (the engine
  `ports.overlay_callback` cannot be used: `RuntimeEntryBridge::handlePortsOverlay`
  requires running engine and re-enters `engine.tick()`). Localization must
  supply the label text or fall back honestly.
- **Notice phase:** agent-19 owns legal-notice skip; `BootSliceResult::notice_skips`
  and `RuntimeEngineStatus::boot_notice_skips` are now exposed for that work, and
  `logo_skip_requested` is deliberately not polled in `kNotice`.
- **Replay:** `pollBootSkipRequest()` returns false for `--replay` and never
  consumes replay frames; a replay-driven boot skip would need an explicit
  boot-phase replay contract (not attempted).
- **Console verification (PENDING, not claimed):** build the PS4 ELF with the
  usual Orbis/GNM=ON pipeline and confirm on hardware that the OP presents,
  that a DualShock 4 Confirm/Cancel press between 0.5 s and the end routes to
  the title while the boot-video presentation stops cleanly, and that a press
  before 0.5 s is ignored. No Orbis toolchain or PS4 hardware was available on
  this RDP.
- **Residual mismatches left open honestly:** no mouse pointer click on the
  SkipButton rect; no ~2 s fade-out before title; no visible Skip button
  overlay during boot; live pad skip itself unexercised on hardware.
