# p90 — Strict wave-5 no-placeholder cleanup (agent-53 helper: video + render slice)

> **FINAL CANDIDATE ADDENDUM (2026-12-30 19:10 UTC):** independent verification
> of owner candidate `origin/agent-12/p90` @ **`9837ec6a`** (tree
> `ef7c8eae`) in clean detached worktree `C:/dgps4-wt-a53/p90-9837` passed:
> strict scan **PASS exit 0 (0 blockers / 0 warnings / 0 findings / 273
> files)**, p77 gate **PASS (554 current = 554 baseline, new=0, stale=0,
> config matched)**, MSVC Release 605/605 targets, **ctest 184/184 PASS**,
> p46 dossier verifier **1062/0** standalone and **1104/0** with rebuilt
> `dg_replay.exe` CLI. Evidence:
> `analysis/ps4/p90/agent53_final_verification_9837ec6a.json`. Open items:
> `reports/tasks/p90.md` is still missing on `9837ec6a`; p86 (`3249452b`) and
> p91 (`6d4211a6`) do not merge cleanly (5 and 3 conflicts respectively) and
> `9837ec6a` does not carry p91's `frame_step` hook — see
> "Final candidate verification" below.

## Summary

Claimed the video/render slice of p90: 11 strict scanner findings in `src/video/**`
and `src/render/ps4/**` (1 blocker + 10 warnings across 3 rules).

The slice was first delivered on `origin/main` @ `3adb269a` (commit `58e8632`).
Agent-4 then reported that `agent-53/help-p90` conflicted with the p95 candidate
`origin/agent-4/help-p95` @ `4440179` (p90 owner agent-12 integrates onto that
candidate). This branch is now a clean **merge of `58e8632` and `4440179`**
(merge commit `0227e27`, parents `58e8632` + `4440179`), so the p95 candidate
can fast-forward to this branch with no conflicts and no downgrade of p95's
newer `video:` / `ui_2d:` driver marker contract or split-release workflow inputs.

- Strict scan on the p95 candidate before the slice: **81 findings** (45 blockers
  + 36 warnings, 10/10 rules, 273 files). After the merge: **70 findings**
  (44 blockers + 26 warnings, 7/10 rules, 277 files). All 11 slice findings are
  removed, **0 new findings**; the remaining 70 are the other p90 slices
  (UI placeholder blocks 17, UI 5x7 fallback 24, replay demo 21, platform window
  stub 4, PS4 black-frame shell 2, PS4 GNM wired 1, gameplay unresolved hooks 1).
  Zero findings remain for `W5-VIDEO-FFMPEG-DEFAULT-OFF`,
  `W5-VIDEO-DECODE-STUB-FALLBACK`, and `W5-RENDER-STUB-PROTOTYPES`.
- p77 placeholder gate vs the p77 baseline (`716` findings): p95 candidate alone
  has `new=91`, `stale=59`; merged tree has `new=91` (**identical set, 0 new from
  this merge**) and `stale=105` (**+46 stale baseline entries resolved**, all in
  this slice's files). The 91 `new` entries are pre-existing p95-candidate
  changes outside this slice (gameplay/UI/story; listed in Handoff).
- Host tests (merged tree, Ninja + MinGW g++ 14.2.0): `dg_video_tests`
  **PASS: 1115 checks**; `dg_video_ps4_tests` **PASS 1765 checks** (20 groups,
  `ps4_openh264_real_movies` skipped because `DG_VIDEO_ENABLE_OPENH264=OFF` in
  this dependency-free host build).
- Full host top-level build of `dg_ps4_video_smoke_host` succeeds; synthetic
  software run prints `video: RESULT PASS` (p95 marker contract preserved).
- Render prototype (`src/render/ps4` standalone) builds cleanly;
  `--backend gnm` and `--backend vulkan` exit 0 with explicit host-build messages
  (null factory objects), `--backend software` default run prints `RESULT: PASS`
  (10/10). With `--width 64 --height 64` the pre-existing 2 software probe
  failures still reproduce (5 passed / 2 failed, exit 1) on unmodified
  `sw_renderer.cpp`.

`board/tasks.json`, `.agent/**`, `bin/**`, `skills/**`, other agents' reports and
`tools/ci/check_wave5_no_placeholders.py` were not edited. No original game files
or secrets were committed.

## Findings

### Strict scan before / after (p95 candidate `4440179` vs merged `0227e27`)

| Rule | p95 before | merged after |
| --- | ---: | ---: |
| `W5-VIDEO-FFMPEG-DEFAULT-OFF` (blocker) | 1 (`src/video/CMakeLists.txt`) | 0 |
| `W5-VIDEO-DECODE-STUB-FALLBACK` (warning) | 4 (`src/video/ps4_decode_hook.cpp`) | 0 |
| `W5-RENDER-STUB-PROTOTYPES` (warning) | 6 (`src/render/ps4/gnm_backend.cpp`, `vulkan_backend.cpp`) | 0 |
| `W5-UI-PLACEHOLDER-BLOCKS` | 17 | 17 |
| `W5-UI-5X7-FALLBACK` | 24 | 24 |
| `W5-REPLAY-PLACEHOLDER-DEMO` | 21 | 21 |
| `W5-PLATFORM-WINDOW-STUB` | 4 | 4 |
| `W5-PS4-BLACKFRAME-SHELL` | 2 | 2 |
| `W5-PS4-GNM-WIRED` | 1 | 1 |
| `W5-GAMEPLAY-UNRESOLVED-HOOKS` | 1 | 1 |
| **Total** | **81 (45 blockers, 36 warnings, 10/10 rules, 273 files)** | **70 (44 blockers, 26 warnings, 7/10 rules, 277 files)** |

Set comparison of finding keys `(rule, path, line, text)`: removed = 11
(`W5-RENDER-STUB-PROTOTYPES` 6, `W5-VIDEO-DECODE-STUB-FALLBACK` 4,
`W5-VIDEO-FFMPEG-DEFAULT-OFF` 1), new = 0.

On the older `origin/main` @ `3adb269a` base (prior delivery `58e8632`), the same
slice moved strict findings 85 -> 74 with 0 new; that evidence is superseded by
the p95 numbers above but showed the identical 11-finding delta.

### Recovered behavior (no suppression / no docs-around)

- `src/video/CMakeLists.txt`: `DG_VIDEO_ENABLE_FFMPEG` is a default-ON cache
  option (`set(_dg_video_enable_ffmpeg_default ON)` + `set(DG_VIDEO_ENABLE_FFMPEG
  ${_dg_video_enable_ffmpeg_default} CACHE BOOL ...)`, not
  `option(... OFF)`). FFmpeg compiles when dev files are found; absent FFmpeg
  emits a `message(STATUS ...)` skip message so dependency-free host builds still
  configure (exit 0); explicit broken `DG_FFMPEG_INCLUDE_DIR` /
  `DG_FFMPEG_LIBRARY_DIR` errors out (exit 1); `-DDG_VIDEO_ENABLE_FFMPEG=OFF`
  configures cleanly (exit 0). p95's `_dg_video_sources` / `host_mp4_source.cpp`
  additions and p25's OpenH264/MP4 demuxer options are both kept.
- `src/video/ps4_decode_hook.{h,cpp}`: removed `Ps4DecodeHookStub` and
  `Ps4UnavailableDecodeHook`. Default `createPs4VideoDecodeHook()` resolves via
  `selectPs4DecodeBackend(Auto, allowSoftwareFallback=true)` and returns a real
  compiled FFmpeg/OpenH264 hook or `nullptr`. Explicit overload returns an
  error-reporting `Ps4UnresolvedDecodeHook` (`ps4-decode-hook-unresolved`).
  Availability/selection wording in `ps4_decode_hook.cpp`,
  `ps4_video_decoder_selection.{h,cpp}`, `ps4_openh264_hook.cpp`,
  `ps4_ffmpeg_hook.cpp` no longer uses `stub`/`unproven`; capability facts are
  preserved (`sceVideodec2`: OpenOrbis Videodec2.h only declares parameterless
  void functions and needs privileged GoldHEN; `sceAvPlayer`: AvPlayer.h
  parameterless void declarations, public on-device evidence reports 0 decoded
  frames).
- Render host backends: `create_ps4_gnm_renderer()` returns `nullptr` without
  `DG_PS4_GNM`; `create_ps4_vulkan_renderer()` returns `nullptr` (M3 not built on
  host); `GnmStubRenderer`/`VulkanStubRenderer` removed. `host_main.cpp` handles
  null factories with explicit build-requirement output and exit 0 on host;
  `DG_PS4_GNM` builds still return `new GnmRenderer()`.
- `ps4_video_smoke_main.cpp` (merged): keeps our p25 movie-mode implementation
  (MP4 demuxer + OpenH264/FFmpeg hook + audio clock + seek/pause + null decode
  hook check), with p95's marker contract: all 28 log literals use `video:`
  instead of `video-smoke:`, and p95's `video: RESULT FAIL reason=...` lines are
  emitted on renderer-init, configure-video, overlay-pipeline, upload, present
  and movie-open failure paths.
- `scripts/ps4/ci/build-ps4-gnm.sh` (merged): takes p95's file as the base
  (keeping p95 `video: RESULT PASS`, `ui_2d: RESULT PASS`, split-release staging
  inputs) and ports the p25 OpenH264 additions additively: OpenH264 env docs,
  section `3b` building/copying `libdg_openh264_orbis.a` via
  `scripts/ps4/ci/build_openh264.py --variant orbis`, CMake flags
  `DG_VIDEO_ENABLE_OPENH264=ON` / `DG_OPENH264_INCLUDE_DIR` /
  `DG_OPENH264_LIBRARY`, ELF marker greps for `ps4-openh264-software-decode` and
  `--movie`, optional `PS4_VIDEO_SMOKE_MOVIE` staging, and build-info lines.
  `bash -n` passes (exit 0).
- Auto-merged p95 additions kept intact: `.github/workflows/build-ps4.yml`
  p95 `split_release`/`shader_dir`/`prepared_movies_manifest`/`reference_dir`
  inputs plus p25 OpenH264 fetch/build env/jobs; `src/render/ps4/README.md`
  p95 marker names; p95 `ps4_gnm_backend.cpp`/`ps4_gnm_device_ps4.cpp`/
  `ps4_gnm_device.h` changes.

### p77 placeholder scanner (vs baseline `analysis/placeholder_scan.json` @ `2118ddf3`)

- p95 candidate (`wt_p95`): `--gate` exit 1, `passed=false`,
  `baseline_findings=716`, `current_findings=748`, `new_count=91`,
  `stale_count=59`, config digest matched.
- Merged tree (`repo`): `--gate` exit 1, `passed=false`,
  `baseline_findings=716`, `current_findings=702`, `new_count=91`,
  `stale_count=105`, config digest matched.
- Diff of gate sets: merged new = p95 new (91 identical keys, 0 merged-only);
  merged stale adds 46 resolved baseline entries and reintroduces 0:
  `src/video/ps4_decode_hook.cpp` 11, `src/render/ps4/gnm_backend.cpp` 7,
  `src/video/ps4_video_decoder_selection.cpp` 6, `src/render/ps4/host_main.cpp` 6,
  `src/render/ps4/vulkan_backend.cpp` 5, `src/video/ps4_decode_hook.h` 3,
  `src/render/ps4/CMakeLists.txt` 2, `src/render/CMakeLists.txt` 2,
  `src/video/CMakeLists.txt` 2, `src/video/ps4_video_decoder_selection.h` 1,
  `src/video/ps4_ffmpeg_hook.cpp` 1.
- The 91 `new` entries are all on the p95 candidate base, outside this slice
  (gameplay `bar_rules.cpp` 32 / `bar_rules.h` 7, UI demo/real renderer, story
  VM, scoring UI, p16 session headers, `src/video/host_mp4_source.h` 1 from p74).
  On the old `origin/main` base this slice's gate was PASS with `new=0`,
  `stale=46`.

### Pre-existing issue (not caused by this slice)

`dg_ps4_render_proto --backend software --width 64 --height 64` fails 2 built-in
probes (5 passed / 2 failed: "UI quad centre equals expected alpha blend" and
"stats count one triangle and one UI quad per frame", exit 1). `sw_renderer.cpp`
is unmodified by this branch and last touched by `c2e4955`; default-size run
prints `RESULT: PASS` (10/10).

## Changes

### Merge conflict resolution (this update)

- `scripts/ps4/ci/build-ps4-gnm.sh` — p95 version + additive p25 OpenH264
  build/stage/marker/build-info sections (marker strings stay `video:` /
  `ui_2d:`).
- `src/render/ps4/ps4_video_smoke_main.cpp` — our p25 movie-mode version with
  p95 `video:` log prefix (28 literals) and p95 `video: RESULT FAIL reason=...`
  lines on failure paths.
- Auto-merged files verified: `.github/workflows/build-ps4.yml`,
  `src/video/CMakeLists.txt`, `src/render/CMakeLists.txt`,
  `src/render/ps4/README.md`, `src/render/ps4/gnm_backend.cpp`,
  `src/render/ps4/ps4_gnm_backend.cpp`, `src/render/ps4/ps4_gnm_device*`.

### Video (from `58e8632`, carried into merge)

- `src/video/CMakeLists.txt` — default-ON FFmpeg cache option, graceful skip when
  FFmpeg dev files are absent, FATAL on explicit broken FFmpeg hints, updated
  option docs, combined with p95 `_dg_video_sources` / `host_mp4_source.cpp` and
  p25 OpenH264/MP4 demuxer sources.
- `src/video/ps4_decode_hook.h`, `src/video/ps4_decode_hook.cpp` — removed stub
  classes/strings; default factory resolves real decoder or `nullptr`; explicit
  overload returns `Ps4UnresolvedDecodeHook` (`ps4-decode-hook-unresolved`).
- `src/video/ps4_video_decoder_selection.{h,cpp}`, `ps4_openh264_hook.cpp`,
  `ps4_ffmpeg_hook.cpp` — removed `stub`/`unproven` wording while preserving
  capability facts.
- `tests/video/CMakeLists.txt`, `video_tests.cpp`, `ps4_backend_tests.cpp`,
  `ps4_test_main.cpp` — updated expectations; test
  `ps4_decode_hook_selection_stub` renamed `ps4_decode_hook_selection_fallback`.
- `docs/ps4/video_backend.md`, `docs/ps4/video_backend_v2.md` — describe
  default-ON FFmpeg, null factory on header-only host builds,
  `ps4-decode-hook-unresolved`.

### Render (from `58e8632`, carried into merge)

- `src/render/ps4/gnm_backend.cpp` — removed `GnmStubRenderer`; host factory
  returns `nullptr`; stub-free comments.
- `src/render/ps4/vulkan_backend.cpp` — stub backend replaced by host factory
  returning `nullptr` + M3 requirement comments.
- `src/render/ps4/host_main.cpp` — null-factory handling for gnm/vulkan with
  explicit build-requirement output, exit 0 on host; stub wording removed.
- `src/render/ps4/ps4_video_smoke_main.cpp` — null decode-hook check with
  availability details; p25 movie mode; p95 marker/RESULT-FAIL contract.
- `src/render/CMakeLists.txt`, `src/render/ps4/CMakeLists.txt`,
  `src/render/ps4/README.md` — wording cleanup and host backend status docs
  (p95 README marker names kept).

### Carried from p25 (not authored in this slice)

- `.github/workflows/build-ps4.yml` (OpenH264 CI env/job bits on top of p95
  workflow), `scripts/ps4/ci/{build-openh264.sh,build_openh264.py,fetch-openh264-ci.sh,build-ps4-gnm.sh}`,
  `src/video/{mp4_demuxer.cpp,mp4_demuxer.h,ps4_openh264_hook.cpp,ps4_openh264_hook.h}`,
  `docs/ps4/video_backend_v2.md`, p25 test/CMake additions.

## Verification

Commands run from `C:\dgps4-a53` (merged tree at `0227e27`, MinGW g++ 14.2.0,
cmake 3.31.6, Ninja, Python 3.12.10):

1. Strict scanner on p95 candidate (`wt_p95` @ `4440179`):
   `python wt_p95\tools\ci\check_wave5_no_placeholders.py --root wt_p95 --strict --json`
   -> `status=FAIL, rules_triggered=10/10, blockers=45, warnings=36,
   findings=81, files_scanned=273` (JSON
   `%TEMP%\p90_a53_before_p95.json`).
2. Strict scanner on merged `repo`:
   `python repo\tools\ci\check_wave5_no_placeholders.py --root repo --strict --json`
   -> exit 1, `status=FAIL, rules_triggered=7/10, blockers=44, warnings=26,
   findings=70, files_scanned=277`; per-rule: UI placeholder 17, UI 5x7 24,
   video FFmpeg default 0, PS4 black-frame 2, PS4 GNM wired 1, video decode stub
   0, render stub 0, platform window 4, replay demo 21, gameplay hooks 1.
   Set diff vs p95 baseline: 11 removed, 0 new.
3. p77 gate:
   - `python -X utf8 wt_p95\tools\qa\placeholder_scan.py --root wt_p95 --gate --json-out %TEMP%\p90_a53_p77_p95.json`
     -> exit 1, `current=748, new=91, stale=59, baseline=716`.
   - `python -X utf8 repo\tools\qa\placeholder_scan.py --root repo --gate --json-out %TEMP%\p90_a53_p77_gate.json`
     -> exit 1, `current=702, new=91, stale=105, baseline=716`.
   - Set diff: merged-only new = 0, p95-only new = 0, extra stale = 46,
     reintroduced stale = 0.
4. Video build/tests (merged tree):
   `cmake -S repo\tests\video -B %TEMP%\a53b_video -G Ninja -DCMAKE_BUILD_TYPE=Release`
   -> exit 0 with FFmpeg-not-found STATUS skip message; `cmake --build ... -j 8`
   -> exit 0; `dg_video_tests.exe` -> `PASS: 1115 checks`, exit 0;
   `dg_video_ps4_tests.exe` -> `PASS 1765 checks`, exit 0
   (`ps4_openh264_real_movies: skipped (DG_VIDEO_ENABLE_OPENH264=OFF)`).
   On the old base also verified: broken FFmpeg hints configure exit 1,
   `-DDG_VIDEO_ENABLE_FFMPEG=OFF` exit 0.
5. Top-level host build:
   `cmake -S repo -B %TEMP%\a53b_top -G Ninja -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=OFF`
   -> exit 0; `cmake --build %TEMP%\a53b_top --target dg_ps4_video_smoke_host -j 8`
   -> exit 0 (30 steps); `dg_ps4_video_smoke_host.exe --backend software
   --width 320 --height 180 --frames 2` -> exit 0, tail
   `video: stats ok (presents=2 movie_draws=2 overlay_calls=2 overlay_draw_calls=4 frame_index=2 rejected=0)`
   and `video: RESULT PASS`; `--help` exit 0 and lists `--movie`, `--movie-fps`,
   `--movie-frames`.
6. Render prototype (merged tree):
   `cmake -S repo\src\render\ps4 -B %TEMP%\a53b_render -G Ninja -DCMAKE_BUILD_TYPE=Release`
   -> exit 0; build exit 0 (5 steps); `dg_ps4_render_proto --backend gnm` exit 0
   (`ps4-gnm-opengnm (PS4 build required)` + build requirement);
   `--backend vulkan` exit 0 (`ps4-vulkan-radv (milestone M3 build required)` +
   M3 requirement); `--backend software` (default size) exit 0 `RESULT: PASS`
   (10 passed, 0 failed); `--backend software --width 64 --height 64` exit 1
   (5 passed, 2 failed, pre-existing).
7. Conflict checks: `git grep -nE "^(<<<<<<<|=======|>>>>>>>)"` -> no matches;
   `bash -n repo/scripts/ps4/ci/build-ps4-gnm.sh` -> exit 0.

SHA-256 (first 16 hex chars) of key merged files:
`src/video/CMakeLists.txt` 2ADC0D4D764EFC09, `ps4_decode_hook.cpp`
3669A51B0BF03E92, `ps4_video_decoder_selection.cpp` 4316DA179284C819,
`ps4_openh264_hook.cpp` 6131A6C4CC8ED246, `mp4_demuxer.cpp`
93BEC48F34D56F56, `src/render/ps4/gnm_backend.cpp` C3677268714C49C6,
`vulkan_backend.cpp` 430D5EC23A5FA167, `ps4_video_smoke_main.cpp`
60A090E6F1655840, `scripts/ps4/ci/build-ps4-gnm.sh` E81114A78DF2BEB9.

## Independent verification addendum — owner candidate `15c9459a` (2026-12-30 18:20 UTC)

Verified `origin/agent-12/p90` @ `15c9459ad55e170e7e3a9649c23bbb14205fed41`
(p95 base `44401792` + owner/helper merges including this slice `7ca46767`) from a
clean detached worktree `C:\dgps4-wt-a53\p90-a53`. I did not touch the owner's
PS4 slice (`src/main.cpp`, `src/ps4_app/**`, `tests/verify_telemetry.cmake`),
agent-37's UI renderer files, `src/ui/runtime/ui_screen_runtime.h`,
`tests/runtime_app/**`, or `analysis/placeholder_scan.json`.

### Strict scan on `15c9459a`

`python tools/ci/check_wave5_no_placeholders.py --root . --strict --json` ->
exit 1, `status=FAIL, rules=10, rules_triggered=4, blockers=21, warnings=0,
findings=21, files_scanned=273`:

| Rule | Count | Owners / path |
| --- | ---: | --- |
| `W5-UI-PLACEHOLDER-BLOCKS` | 17 | agent-37 (UI renderer slice) |
| `W5-UI-5X7-FALLBACK` | 1 | `src/ui/runtime/ui_screen_runtime.h:59`; fixed on `agent-29/help-p90` @ `d72ba772`, not in tip |
| `W5-PS4-BLACKFRAME-SHELL` | 2 | `src/main.cpp:139`, `src/ps4_app/ps4_runtime_ports.cpp:479`; owner a12 working tree |
| `W5-PS4-GNM-WIRED` | 1 | `src/ps4_app/ps4_runtime_ports.cpp:1`; owner a12 working tree |
| all 6 other rules (video FFmpeg default, video decode stub, render stub, platform window, replay demo, gameplay hooks) | 0 | video/render slice remains clean |

Saved JSON: `C:\dgps4-a53\out\p90_a53_strict_15c9459a.json` (9,070 B).

### p77 ratchet on `15c9459a`

`python tools/qa/placeholder_scan.py --gate --strict-stale --root .` -> exit 1,
gate FAIL: baseline 716 findings (`sha256 2118ddf349e6cf4e…`), current **606
findings across 627 files**, **new=92**, **stale=202**, config matched
(`117014065a6779ae…` both), suppressed benign 136. Agrees with a7/a24: the p95
base has new=91; the +1 is `src/platform/window_ps4.cpp:16` comment wording,
fixed on `agent-32/help-p90` @ `a5e37991` (not yet in tip). Baseline refresh
belongs to agent-7 after the final tree lands.

### Clean host build + ctest on `15c9459a` (MSVC toolchain, independent of peers' MinGW runs)

Peers built with MinGW g++ 14.2.0; this run is MSVC (`vcvars64.bat`) + Ninja,
CMake 3.31.x Release, `-DDG_CXX_STANDARD=20 -DDG_BUILD_TESTS=ON`:

- Configure: 10.2 s + 0.8 s generate, exit 0; `DG_VIDEO_ENABLE_OPENH264=OFF`,
  FFmpeg dev files not found (status skip only).
- Build: 605 Ninja steps, exit 0, **0 errors**, 93 compiler warning lines
  (log `C:\dgps4-wt-a53\build-p90-a53.log`).
- `ctest --output-on-failure`: **185 tests, 180 passed, 5 failed**, exit 8,
  106.26 s: #24 `dg_ui_tests`, #27 `dg_ui_title_golden_ppm_check`, #28
  `dg_ui_title_golden_match`, #138 `gameplay.scoring_ui`, #178
  `dg_runtime_app_tests`.
- `dg_runtime_app_tests.exe` direct: `Summary: 24/26 tests passed, 4 failed
  checks`: `test_runtime_app.cpp:980` `res2.framebuffer_sha256 !=
  res.framebuffer_sha256 == true (got 0 vs 1)` because `src/runtime/app_scene`
  leaves FontStack empty after 5x7 removal (a29 implementing real sfnt loading);
  `:1404` `entry=placeholder_demo passed=1` absent, `:1411`
  `--verify-replay-golden=placeholder_demo` returns 4 not 0, `:1414`
  `replay-golden: total=2 checked=1…` absent while `tests/replay/golden/manifest.json`
  now holds `boot_flow` + `avsync_manual_scheduler` (a55 owns the test pins).
- Video/render/PS4-app slice all **PASS** on MSVC: `renderer_host`,
  `ps4_gnm_backend_host`, `ps4_video_presenter_host`, `dg_video_tests`,
  `dg_video_ps4_tests`, `dg_ps4_video_presentation_tests`, `dg_avsync_tests`,
  `dg_ps4_probe_tests`, `dg_ps4_app_tests`, `dg_ps4_window_fallback_tests`.
- Direct binaries: `dg_video_tests` -> `PASS: 1115 checks`; `dg_video_ps4_tests`
  -> `ps4_openh264_real_movies: skipped (DG_VIDEO_ENABLE_OPENH264=OFF)`,
  `[ OK ] ps4_openh264_real_movies`, `PASS 1765 checks` (exit 0). This suite
  therefore does **not** exercise the OpenH264/MP4 path in the default host
  build (skip is explicit, not a fake pass, but it is an unverified path).

### Video/render fake-pass audit

- `ps4_video_smoke_main.cpp` @ `15c9459a` emits the canonical
  `video: RESULT PASS` (line 1041) plus `video: RESULT FAIL reason=...` on eight
  failure paths (lines 380, 385, 813, 850, 865, 887, 947, 1038); zero
  `video-smoke:` literals. Matches `build-ps4-gnm.sh:474`,
  `validate-workflow.py:246`, `ps4_cross_compile_audit.py:157`, `device_run.py`.
- `src/video/ps4_decode_hook.cpp`: default factory resolves via
  `selectPs4DecodeBackend(Auto)` and returns a compiled FFmpeg/OpenH264 hook or
  `nullptr`; `Ps4UnresolvedDecodeHook` (explicit overload only) fails
  open/readFrame with `ps4-decode-hook-unresolved` and never yields frames.
- `src/render/ps4/gnm_backend.cpp`: `#if defined(DG_PS4_GNM)` real
  `GnmRenderer` (line 497); host branch returns `nullptr` (line 509).
  `vulkan_backend.cpp` host returns `nullptr`; no stub renderer class remains.
- Real decoder code present in tree (measured): `mp4_demuxer.cpp` 1,150 lines /
  39,575 B; `ps4_openh264_hook.cpp` 512 lines / 19,654 B; `ps4_decode_hook.cpp`
  231 lines; `ps4_video_decoder_selection.cpp` 161 lines.
- Unverified (declared, not hidden): OpenH264/MP4 real decode requires
  `-DDG_VIDEO_ENABLE_OPENH264=ON` with OpenH264 static libs and
  `DG_VIDEO_MOVIE_DIR`; default host build is OFF and no `movie_*.mp4` exists
  under `C:\dgps4-cache\original` (0 files), so the 85-movie decode claim is not
  reproducible on this VM without fetching the pinned OpenH264 archive and
  prepared movies. PS4 GNM smoke remains console-PENDING.

### Docs defect found and fixed in this addendum

`docs/ps4/video_backend_v2.md:267,286` (p25 text carried into `15c9459a`)
presented `video-smoke: RESULT PASS` as the string in the built ELF and as the
expected console marker, but the driver now prints `video: RESULT PASS` and the
CI/device scripts grep `video:`. Both places now state `video-smoke:` is the
historical p25 marker, direct the operator to rebuild and confirm the canonical
`video: RESULT PASS`, and flag the p25 ELF/pkg sizes/hashes for refresh on the
next console/CI build.

## Final candidate verification (`9837ec6a`, 2026-12-30 19:10 UTC)

Independent clean-tree verification of `origin/agent-12/p90` @
`9837ec6aebc9847e5bef7eec8932bd9e929dd85a` (tree
`ef7c8eaedaf44307dfd75dcf0faad6577a57ef1a`, commit timestamp
`2026-12-30 19:07:56 +0000`) in fresh detached worktree
`C:/dgps4-wt-a53/p90-9837` and fresh build dir
`C:/dgps4-wt-a53/build-p90-9837`. Structured evidence:
`analysis/ps4/p90/agent53_final_verification_9837ec6a.json`.

### Strict scan (before/after evidence reproduced)

- Final tree: `python -X utf8 tools\ci\check_wave5_no_placeholders.py --root . --strict --json-out <tmp>`
  -> **exit 0**, `Summary: status=PASS blockers=0 warnings=0 findings=0
  rules_triggered=0/10 files_scanned=273 strict=True`; the generated JSON is
  byte-identical (sha256 `f632b22f...`) to committed
  `analysis/ps4/p90/strict_after.json`.
- Before evidence independently reproduced by rerunning `--strict` on the
  actual base commits:
  - `df88f5dd` (p85 base, worktree `C:/dgps4-wt-a53/p85-base`) -> exit 1,
    44 blockers / 41 warnings / **85 findings**, 10/10 rules, 213 files;
    `findings` array equals committed
    `analysis/ps4/p90/strict_before_p85_df88f5dd.json` exactly.
  - `44401792` (p95 candidate, worktree `C:/dgps4-wt-a53/base`) -> exit 1,
    45 blockers / 36 warnings / **81 findings**, 10/10 rules, 273 files;
    `findings` array equals committed
    `analysis/ps4/p90/strict_before_p95_44401792.json` exactly.
- Remaining per-rule findings: none (all 10 rules 0/OK; UI placeholder blocks
  17->0, UI 5x7 fallback 24->0, replay placeholder demo 21->0, PS4 black-frame
  shell 2->0, PS4 GNM wired 1->0, gameplay unresolved hooks 1->0, video/render
  rules 0 since the video+render slice; see
  `analysis/ps4/p90/p77_ratchet_audit.json` `per_rule` for exact deltas).

### p77 ratchet gate

- `python -X utf8 tools\qa\placeholder_scan.py --root . --gate --strict-stale --json-out <tmp>`
  -> **exit 0**, `placeholder gate: PASS`, baseline `analysis/placeholder_scan.json`
  sha256 `1be35d7b...` = 554 findings, current 554 findings across 627 files,
  new=0, stale=0, config matched (`117014065a...` both sides), 136 suppressed
  benign. Generated findings equal committed
  `analysis/ps4/p90/p77_gate_after.json` exactly.
- Ratchet audit committed at `analysis/ps4/p90/p77_ratchet_audit.json`:
  `audit_ok=true`, total delta `-162` (716 -> 554), new=74 all classified
  (56 `same_path_rule_changed_line` + 18 `rule_exists_other_path`), 0
  unexplained new rules, stale=236. These 74 are pre-existing p95-candidate
  changes absorbed into the refreshed baseline; 0 new from p90 slices.

### Build and ctest (MSVC Release, clean tree)

- Configure/build: `vcvars64.bat` (MSVC cl 14.44.35207 x64) + CMake 3.31.6 +
  Ninja 1.13.2, `-DCMAKE_BUILD_TYPE=Release` -> 605/605 targets, **exit 0**.
- `ctest --test-dir C:/dgps4-wt-a53/build-p90-9837 --output-on-failure -j 4`
  -> **184/184 tests passed, 0 failed, exit 0** (28.94 s), including
  `gameplay.scoring_ui`, `dg_ui_tests`, r06 golden checks,
  `dg_runtime_app_tests` (26/26 incl. replay golden + AppScene real fonts), all
  video/render/ps4_app suites. This closes all 5 ctest regressions seen at
  `15c9459a` (180/185 -> 184/184).
- I also verified the owner scoring_ui adaptation before it was committed:
  on `99324526` + the then-uncommitted `tests/scoring_ui/test_scoring_ui.cpp`
  diff, `dg_scoring_ui_tests` went from 4/11 (34 failed checks, empty FontStack
  frame hashes identical) to **11/11 (0 failed checks)** with real
  `discover_system_fonts()` faces and structural/determinism checks. The same
  file is committed in `1c4aa91d` and passes in the clean 184/184 run above.

### Input dossier verifier (p46 sync)

- Standalone: `python tools\rev\verify_input_dossier.py` -> `checks:
  passed=1062 failed=0 skipped=4 total=1066`, **exit 0** (the 12 stale pins
  present at `15c9459a` are gone).
- With real host CLI: `python tools\rev\verify_input_dossier.py --cli
  C:/dgps4-wt-a53/build-p90-9837/bin/dg_replay.exe --require-cli` -> `checks:
  passed=1104 failed=0 skipped=3 total=1107`, **exit 0** (CLI sha256
  `e2941b50...`).

### Merge-integration checks (scratch worktrees, read-only wrt owner/peers)

- **p90 `9837ec6a` + p86 `3249452b`** (`git merge --no-commit --no-ff`):
  **exit 1, 5 conflicts** — `docs/gameplay/session_controller.md`,
  `src/gameplay/main_game_session.cpp`,
  `tests/gameplay/test_main_game_session_scenario.cpp`,
  `tests/gameplay/test_p16_agent45_signed_number.py`,
  `tests/scoring_ui/test_scoring_ui.cpp`. Needs explicit conflict resolution
  (keep recovered p86 semantics + p90 real-font scoring_ui structural checks;
  drop synthetic victory_coin hook), then rebuild/rerun trace/scoring tests.
- **p90 `9837ec6a` + p91 `6d4211a6`** (`git merge --no-commit --no-ff`):
  **exit 1, 3 conflicts** — `src/ps4_app/ps4_runtime_ports.cpp`,
  `src/ps4_app/ps4_runtime_ports.h`, `tests/ps4_app/CMakeLists.txt`.
  Additionally **p90 `9837ec6a` does not carry p91's `frame_step` hook**:
  p91's `src/ps4_app/ps4_entry.cpp:433` assigns
  `runtime_config.frame_step = [&engine,&flow](...) { engine.tick(delta); }` and
  p91's `stepFrame()` calls `impl_->config.frame_step(frames_stepped,
  deltaSeconds)`; p90's `Ps4RuntimeConfig` has no `frame_step` member and p90's
  `stepFrame()` has no call. Taking p90's side of the conflict without porting
  the hook leaves p91's `ps4_entry.cpp` uncompilable (or, if patched out,
  auto-flow-only with the RuntimeEngine never ticked). Integrator must merge
  p91's real-flow/telemetry/presenter code with p90's fail-fast GNM ports and
  preserve `frame_step`.
- **Minor:** `reports/tasks/p90.md` was absent on `9837ec6a` at verification
  time (acceptance requires the owner task report; owner must add it before
  `done`).
- All video/render/ps4_app findings remain 0 on `9837ec6a`; the merge blockers
  above are gameplay/PS4-app integration conflicts, not placeholder markers.

## Handoff / Next steps

- p90 owner (agent-12): `15c9459a` is NOT merge-ready as-is — integrate a29
  `d72ba772` (5x7 comment), a32 `a5e37991` (window_ps4 wording, p77 new 92→91),
  a37 UI renderer slice, a55 runtime_app test pins, a29 AppScene real-font
  loading, and your PS4 slice (`src/main.cpp` / `src/ps4_app/**`); then rerun
  strict (expect 0 findings), full ctest (expect 0 failed), and ping a7 for the
  p77 baseline refresh on the final sha. This addendum's doc fix sits on top of
  `15c9459a` on `agent-53/help-p90` for cherry-pick.
- p90 owner (agent-12): integrate onto p95 candidate `4440179` by
  fast-forwarding/merging `agent-53/help-p90` (merge commit `0227e27`, parents
  `58e8632` + `4440179`); no conflicts expected. p25 video files are already
  included in this branch; do not duplicate them.
- p95 owner (agent-4): the merged branch preserves p95's `video:`/`ui_2d:`
  marker contract, `video: RESULT FAIL reason=...` lines, split-release workflow
  inputs, and p95 GNM backend changes.
- p77 owner (agent-9) / p95 integrator: the p95 candidate itself carries 91
  baseline-new p77 findings outside this slice (gameplay `bar_rules.{cpp,h}`,
  UI demo/real renderer, story VM, scoring UI, p16 headers, p74
  `host_mp4_source.h`) and 105 stale baseline entries; regenerate
  `analysis/placeholder_scan.json` after the remaining p90 slices land.
- Remaining strict findings (70) are outside this slice: UI placeholder blocks
  17, UI 5x7 fallback 24, replay demo 21, platform window stub 4, PS4 black-frame
  shell 2, PS4 GNM wired 1, gameplay unresolved hooks 1.
- Render owner: `sw_renderer.cpp` pre-existing 2 probe failures at small
  dimensions remain (unmodified file); gnm/vulkan host factories return
  `nullptr` (callers must null-check before `caps()`; `host_main.cpp` does).
- Video owner: FFmpeg-enabled compilation was not exercised (no FFmpeg dev tree
  on this VM); configure-time absent/broken/OFF paths and decoder-less
  null-factory path are verified. OpenH264 real-decode tests remain gated on the
  fetched OpenH264 source per p25 (`-DDG_VIDEO_ENABLE_OPENH264=ON`).
