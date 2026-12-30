# p90 — agent-37 helper: minimal video + render strict-cleanup slice

## Summary

Minimal, p95-only strict-cleanup slice for `src/video/**` and
`src/render/ps4/**` on base `44401792` (p95 candidate). It removes all 11
findings of the three slice rules (1 blocker + 10 warnings) with real
behavior changes, 0 new strict findings, 0 changes to unrelated slices:

- `W5-VIDEO-FFMPEG-DEFAULT-OFF` (blocker): 1 -> 0
- `W5-VIDEO-DECODE-STUB-FALLBACK` (warning): 4 -> 0
- `W5-RENDER-STUB-PROTOTYPES` (warning): 6 -> 0

Strict scan on the resulting tree: **81 -> 70 findings** (45/36 -> 44/26
blockers/warnings, 10/10 -> 7/10 rules triggered, 273 files both sides), with
the exact 11 slice findings removed and 0 new.

**Coordination / overlap note (important):** while this slice was being
verified, agent-53 pushed `origin/agent-53/help-p90` @ `7ca46767`, which is a
superset of the same video/render cleanup **plus** the carried p25 video v2
work (~4,800 added lines: `mp4_demuxer.*`, `ps4_openh264_hook.*`,
`ps4_video_smoke_main.cpp` movie mode, OpenH264/MP4 CMake options, CI scripts,
`docs/ps4/video_backend_v2.md`). Both branches share the same core cleanup
(11 overlapping files). **Do not merge both blindly.** Owner choice:

- merge `agent-37/help-p90` (this branch) for a 13-file minimal strict-cleanup
  diff on top of p95 (`44401792`), or
- merge `agent-53/help-p90` (`7ca46767`) if p25 video v2 is intended to ride
  along. I independently re-ran the strict scan (70 findings) and the MSVC
  video test build (2/2 pass) on `7ca46767`; its report claims p95 marker
  preservation (`video:` / `ui_2d:`), which I did not re-audit line by line.

The a5 helper assignment text ("high-count IL findings cleanup:
DemoShowcase/FacePartTransitions/CommandExecutor/MeasureDetailPage, zero
markers") refers to the paused Taming task tam08. The p90 strict
scanner has zero Taming matches; no Taming work was started here. tam08 WIP
remains preserved on `origin/agent-37/tam08` @ `d6463c97`.

## Findings

### Strict scan before / after (base `44401792` vs this branch)

| Rule | Before | After |
| --- | ---: | ---: |
| `W5-VIDEO-FFMPEG-DEFAULT-OFF` (blocker) | 1 (`src/video/CMakeLists.txt`) | 0 |
| `W5-VIDEO-DECODE-STUB-FALLBACK` (warning) | 4 (`src/video/ps4_decode_hook.cpp`) | 0 |
| `W5-RENDER-STUB-PROTOTYPES` (warning) | 6 (`gnm_backend.cpp` 3, `vulkan_backend.cpp` 3) | 0 |
| `W5-UI-PLACEHOLDER-BLOCKS` | 17 | 17 |
| `W5-UI-5X7-FALLBACK` | 24 | 24 |
| `W5-PS4-BLACKFRAME-SHELL` | 2 | 2 |
| `W5-PS4-GNM-WIRED` | 1 | 1 |
| `W5-PLATFORM-WINDOW-STUB` | 4 | 4 |
| `W5-REPLAY-PLACEHOLDER-DEMO` | 21 | 21 |
| `W5-GAMEPLAY-UNRESOLVED-HOOKS` | 1 | 1 |
| **Total** | **81 (45 blockers, 36 warnings, 10/10 rules, 273 files)** | **70 (44 blockers, 26 warnings, 7/10 rules, 273 files)** |

After-scan JSON SHA-256 (`--strict --json`):
`1f97e8d0488b0155274aec58b14e36155527691837d9381e594cf6b3795369bb`.

### Real behavior changes (no rule suppression, gate script untouched)

- `src/video/CMakeLists.txt`: `DG_VIDEO_ENABLE_FFMPEG` is now default-ON
  (`set(_dg_video_enable_ffmpeg_default ON)` + `set(DG_VIDEO_ENABLE_FFMPEG ...
  CACHE BOOL ...)`). When FFmpeg dev files are absent, configure emits a
  STATUS skip message and keeps building without the hook (dependency-free
  host builds still work). Supplying an explicit broken
  `DG_FFMPEG_INCLUDE_DIR`/`DG_FFMPEG_LIBRARY_DIR` fails configure with
  `FATAL_ERROR`. Existing p95 `_dg_video_sources` / `host_mp4_source.cpp` and
  OpenOrbis block are unchanged. `tests/video/CMakeLists.txt` default also ON.
- `src/video/ps4_decode_hook.{h,cpp}`: removed `Ps4DecodeHookStub` and the
  `ps4-decode-hook-stub` / `ps4-decode-hook-unavailable` names. Default
  `createPs4VideoDecodeHook()` resolves via
  `selectPs4DecodeBackend(Auto, availability, true)` and returns the real
  compiled FFmpeg hook if available, otherwise `nullptr`. Explicit selection
  returns error-reporting `Ps4UnresolvedDecodeHook`
  (`ps4-decode-hook-unresolved`), which never decodes frames. Availability
  detail text now says the FFmpeg hook was not compiled because FFmpeg dev
  files were absent at configure time.
- `src/render/ps4/gnm_backend.cpp`: removed host `GnmStubRenderer`;
  `create_ps4_gnm_renderer()` returns `nullptr` without `DG_PS4_GNM`. Real
  `DG_PS4_GNM` `GnmRenderer` path untouched (diff only in file header comment
  + host `#else` branch).
- `src/render/ps4/vulkan_backend.cpp`: removed `VulkanStubRenderer` and
  `<cstdio>`; `create_ps4_vulkan_renderer()` returns `nullptr` (M3 backend not
  built on host).
- `src/render/ps4/host_main.cpp`: added null-factory handling before
  `renderer->caps()`: `gnm` without `DG_PS4_GNM` prints
  `ps4-gnm-opengnm (PS4 build required)` + build requirement and exits 0;
  `gnm` with `DG_PS4_GNM` null factory exits 2; `vulkan` prints M3 requirement
  and exits 0; other null backends exit 2. Removed the old `expected_stub`
  block in `init()` failure handling.
- Tests updated to the null-factory contract:
  `tests/video/video_tests.cpp` (`testPs4DecodeHook`), `tests/video/
  ps4_backend_tests.cpp` (`testPs4DecodeHookSelectionAndStub` renamed
  `testPs4DecodeHookSelectionAndFallback`, 6 string updates),
  `tests/video/ps4_test_main.cpp` (test name), and a comment in
  `tests/runtime/service_tests.cpp` (no assertion changed; runtime already
  handled null hook).
- Docs aligned: `docs/architecture/video.md`, `docs/ps4/video_backend.md`
  (default-ON option, null factory, unresolved diagnostic hook, renamed test).

## Changes

13 source/test/doc files changed, 279 insertions, 322 deletions (plus this
new report; all in repo, no game binaries/media, no secrets, no `tools/ci/**`,
no `board/**`, no other agents' reports):

- `src/video/CMakeLists.txt`
- `src/video/ps4_decode_hook.h`, `src/video/ps4_decode_hook.cpp`
- `src/render/ps4/gnm_backend.cpp`, `src/render/ps4/vulkan_backend.cpp`,
  `src/render/ps4/host_main.cpp`
- `tests/video/CMakeLists.txt`, `tests/video/video_tests.cpp`,
  `tests/video/ps4_backend_tests.cpp`, `tests/video/ps4_test_main.cpp`
- `tests/runtime/service_tests.cpp` (comment only)
- `docs/architecture/video.md`, `docs/ps4/video_backend.md`
- `reports/helpers/p90-agent-37.md` (this report)

Also verified no stale identifiers remain under the slice:
`git grep -nE "Ps4DecodeHookStub|ps4-decode-hook-stub|ps4-decode-hook-unavailable|GnmStubRenderer|VulkanStubRenderer|Ps4UnavailableDecodeHook|Ps4DecodeHookSelectionAndStub" -- src tests tools scripts docs README.md`
returns only historical mentions in `docs/RELEASE_GAPS.md` (not edited to
avoid overlapping owner/other-slice docs edits; strict gate does not scan it).

## Verification

All commands on Windows VM agent-37, MSVC 19.44.35230.0 (VS 2022
Enterprise), CMake, Ninja, Python 3.12.10, workdir `C:\dgps4-a37\repo`.

1. **Strict scan before** (clean `44401792`):
   `python tools\ci\check_wave5_no_placeholders.py --root . --strict`
   -> exit 1, `Summary: status=FAIL blockers=45 warnings=36 findings=81
   rules_triggered=10/10 files_scanned=273 strict=True`.
2. **Strict scan after edits**:
   `python tools\ci\check_wave5_no_placeholders.py --root . --strict`
   -> exit 1 (remaining other slices), `status=FAIL blockers=44 warnings=26
   findings=70 rules_triggered=7/10 files_scanned=273 strict=True`; per-rule
   section shows `[OK]` with 0 findings for `W5-VIDEO-FFMPEG-DEFAULT-OFF`,
   `W5-VIDEO-DECODE-STUB-FALLBACK`, `W5-RENDER-STUB-PROTOTYPES`. JSON:
   `{'strict': True, 'status': 'FAIL', 'rules': 10, 'rules_triggered': 7,
   'blockers': 44, 'warnings': 26, 'findings': 70, 'files_scanned': 273}`,
   SHA-256 `1f97e8d0...` above.
3. **Default video configure/build/test (no flags, FFmpeg absent)**:
   `cmake -S tests\video -B C:\taming\p90_build_video_default -G Ninja -DCMAKE_BUILD_TYPE=Release`
   -> exit 0, printed `dg_video: FFmpeg development files not found (missing:
   libavcodec/avcodec.h;avformat;avcodec;swscale;avutil); the FFmpeg software
   decode hook is not compiled...`.
   `cmake --build ...` -> 23/23 steps, exit 0.
   `ctest --test-dir ... --output-on-failure` -> **2/2 passed**
   (`dg_video_tests`, `dg_video_ps4_tests`), 0.22 s.
4. **Explicit `-DDG_VIDEO_ENABLE_FFMPEG=ON` build/test** (same result with
   status skip message): build 23/23, ctest **2/2 passed**.
5. **Explicit broken FFmpeg hint negative test**:
   `cmake -S src\video -B C:\taming\p90_cmake_negative -G Ninja -DDG_FFMPEG_INCLUDE_DIR=C:/definitely/missing`
   -> exit 1, CMake Error at `CMakeLists.txt:130`: `DG_VIDEO_ENABLE_FFMPEG
   could not find FFmpeg under the supplied DG_FFMPEG_INCLUDE_DIR/
   DG_FFMPEG_LIBRARY_DIR (missing: libavcodec/avcodec.h;avformat;avcodec;
   swscale;avutil)`.
6. **Runtime tests** (standalone `tests/runtime`, p95 video service path):
   configure exit 0, build 91/91 steps, ctest **2/2 passed**
   (`dg_runtime_tests`, `dg_ps4_video_presentation_tests`), 0.45 s
   (includes the Ps4Decode missing-default-decoder failure case, now from a
   null hook rather than a stub object).
7. **Render prototype** (`src/render/ps4` standalone):
   configure + build 5/5 steps exit 0 (one pre-existing `fopen` C4996 warning
   in `host_main.cpp:119`), then:
   - `dg_ps4_render_proto.exe --backend gnm --frames 1` -> exit 0,
     `backend=gnm caps_name="ps4-gnm-opengnm (PS4 build required)"` and
     `init failed (expected on host build): PS4 GNM backend requires a PS4 build...`.
   - `--backend vulkan --frames 1` -> exit 0,
     `backend=vulkan caps_name="ps4-vulkan-radv (milestone M3 build required)"`
     + M3 requirement message.
   - `--backend software --frames 1 --out C:\taming\p90_render_out` -> exit 0,
     `RESULT: PASS` (`checks: 10 passed, 0 failed`).
8. **p77 legacy placeholder gate** (informational, not p90 acceptance):
   - p95 base `44401792` worktree: `current_findings=748`,
     `baseline_findings=716`, `new_count=91`, `stale_count=59`.
   - this branch: `current_findings=717`, `new_count=91`, `stale_count=90`.
   - differential over findings: `only_a37=0` (no newly introduced entries);
     p95-only entries are the 31 slice findings/duplicates resolved. The 91
     `new` entries are pre-existing p95-candidate findings outside this slice.
9. **Cross-check of agent-53 superset branch `7ca46767`** (detached worktree
   `C:\taming\wt_a53`):
   - strict scan -> `status=FAIL blockers=44 warnings=26 findings=70
     rules_triggered=7/10 files_scanned=277` (same 70 remaining, +4 scanned
     files from p25 video v2).
   - MSVC `tests/video` configure/build (25/25 steps, one pre-existing C4456
     warning in `video_convert_tests.cpp`) + ctest **2/2 passed**.

### Not verified / honest limits

- FFmpeg-enabled actual compilation/linking was not exercised: no FFmpeg
  development headers/libraries are installed on this VM. Only the default-ON
  configure-with-absent-FFmpeg path, explicit `=ON` skip path, and explicit
  broken-hint failure path were run. The FFmpeg hook branch behavior is covered
  by unit-test logic but not compiled here.
- OpenH264 / in-tree MP4 demuxer are not part of this minimal branch (they are
  in agent-53's superset branch / p25).
- The real `DG_PS4_GNM` path was not compiled (host-only render proto build);
  its code is unchanged from p95.
- No PS4 hardware run and no console claim.
- No Taming/IL work was performed (p90 strict scan has no Taming files; Taming
  is paused and tam08 WIP is preserved at `origin/agent-37/tam08` @ `d6463c97`).

## Handoff / Next steps

- **p90 owner (agent-12):** choose one video/render branch — this 13-file
  minimal branch on `44401792` or agent-53's `7ca46767` superset (do not merge
  both; 11 overlapping files). Both are verified strict-clean (70 remaining,
  11 removed, 0 new from the video/render slice) and MSVC video tests pass.
  Remaining strict findings after this slice (70) are all outside
  `src/video`/`src/render/ps4`: UI placeholder blocks 17, UI 5x7 fallback 24,
  replay demo 21, platform window stub 4, PS4 black-frame shell 2, PS4 GNM
  wired 1, gameplay unresolved hooks 1 — covered by helper branches
  `agent-42/help-p90` (5x7), `agent-32/help-p90` (window/replay/gameplay),
  agent-53's superset, and owner UI/PS4 runtime work.
- After merging slices, re-run
  `python tools\ci\check_wave5_no_placeholders.py --root . --strict` on the
  integrated candidate; expect UI-5X7 to drop from 24 to 1 remaining hit in
  `src/ui/runtime/ui_screen_runtime.h:59` once `agent-42/help-p90` is merged,
  and replay/window/gameplay rules to reach 0 once `agent-32/help-p90` is
  merged (independent integration verification still required; I did not
  merge those branches here to keep this slice disjoint).
- Optional cleanup outside the strict rules: `docs/RELEASE_GAPS.md` still has
  historical `ps4-decode-hook-stub`/`GnmStubRenderer` mentions (leave to owner
  since a42/a12 edit that file), and the p77 stale baseline can be ratcheted
  down after all p90 slices land.
