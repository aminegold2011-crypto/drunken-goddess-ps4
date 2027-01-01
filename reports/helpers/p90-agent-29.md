# p90 — helper agent-29: 5x7 comment fix, AppScene real-font regression fix, independent verification

## Summary

Helper slice on `origin/agent-12/p90` @ `15c9459a` (branch `agent-29/help-p90` @ `a52ab599`).
Delivered two real fixes and one cherry-picked wording fix, plus an independent audit of the
merged helper slices (a42 5x7 removal, a32 window/replay/gameplay, a53 video/render) with a full
host MinGW g++ 14.2.0 / Ninja build and 185-test ctest run.

- Strict wave-5 placeholder gate on `15c9459a`: **21 findings** (21 blockers, 0 warnings) ->
  **20 findings** on this branch. The last `W5-UI-5X7-FALLBACK` finding is removed; the remaining
  20 are a37's 17 `W5-UI-PLACEHOLDER-BLOCKS` and owner a12's 3 PS4 runtime findings
  (`W5-PS4-BLACKFRAME-SHELL` x2, `W5-PS4-GNM-WIRED` x1).
- Found and fixed a real post-5x7 regression: `dg::app::AppScene` still used an empty `FontStack`,
  so after the bitmap fallback removal the host runtime shell drew **zero** text quads
  (`dg_runtime_app_tests::script_drives_boot_gameplay_pause_settings` failed the framebuffer
  hash-equality check). AppScene now loads real sfnt faces and exposes `--font FILE[#FACE_INDEX]`.
- p77 placeholder scan gate vs p95 candidate `44401792`: `new=91` (identical finding set except two
  net-0 rule reclassifications in a37-owned demo comments), `stale=203` (vs 59), `current=604`
  (vs 748). Gate still exits 1 because the 91 "new" entries are pre-existing p95-candidate
  findings outside the p90 slice; there are **0 new p90-introduced findings**.
- Verified the merged slices are genuine (no fake passes): a42 font stack/atlas/tests/audit
  re-pins, a32 recovered BootFlow replay golden + live re-record, a53 real GNM/OpenH264/MP4 paths.
- Residual gaps reported, not hidden: ctest is **180/185** on this branch; the 5 failures are
  pre-existing/stale test pins in a37/a12-owned files (6 r06 UI tests + 2 golden ppm checks,
  30 scoring_ui hash pins, 3 `placeholder_demo` string pins in `test_runtime_app.cpp`, which a55
  owns). `tools/rev/verify_input_dossier.py` also has stale p46 hashes after the golden rename.

## Findings

### Strict scan (`tools/ci/check_wave5_no_placeholders.py --root . --strict`)

| Tree | Findings | Rules triggered | Notes |
| --- | --- | --- | --- |
| p90 start (context) | 81 | — | wave-5 baseline reported by owner |
| `origin/agent-12/p90` @ `15c9459a` | 21 | 4 | 17 UI placeholder blocks, 1 5x7 comment, 2 black-frame, 1 GNM |
| `agent-29/help-p90` @ `a52ab599` | 20 | 3 | 17 UI placeholder blocks (a37), 2 black-frame + 1 GNM (a12) |

Remaining 20 findings on this branch (all outside helper scope):
`src/ui/real/real_screen_renderer.h:48`, `src/ui/runtime/ui_screen_renderer.cpp:95,98,99,115,119,128,134,135,245,253,268`,
`src/ui/runtime/ui_screen_renderer.h:21,22,23,24,32` (17, a37);
`src/main.cpp:139`, `src/ps4_app/ps4_runtime_ports.cpp:479` (black-frame shell), `src/ps4_app/ps4_runtime_ports.cpp:1` (GNM) (3, a12).
Strict JSON summary on this branch: `{"strict": true, "status": "FAIL", "rules": 10, "rules_triggered": 3, "blockers": 20, "warnings": 0, "findings": 20, "files_scanned": 273}`.

### p77 placeholder ratchet (`tools/qa/placeholder_scan.py --gate`)

| Tree | new | stale | current findings | gate exit |
| --- | --- | --- | --- | --- |
| p95 candidate `44401792` | 91 | 59 | 748 | 1 |
| p90 base `15c9459a` | 92 | 202 | 606 | 1 |
| this branch `a52ab599` | 91 | 203 | 604 | 1 |

Comparison of `gate.new` sets p95 vs this branch: same count 91; only difference is two net-0
reclassifications in a37-owned files (`src/ui/demo/real_flow_demo.cpp:12`,
`src/ui/demo/real_screen_demo.cpp:11`: `PH-5X7-FALLBACK-GLYPH` -> `PH-GENERIC-PLACEHOLDER`,
from a42's wording "legacy bitmap fonts"). The +1 regression at `15c9459a` was
`src/platform/window_ps4.cpp:16` ("void placeholders"); fixed by a32's `a5e37991`, cherry-picked
here as `a52ab599`. `new` rules on this branch: GAME-RULEHOOK 37, PH-GENERIC-PLACEHOLDER 28,
CLAIM-UNVERIFIED 12, GAME-CLEANROOM-MARKER 5, GAME-HYPOTHESIS 4, GAME-DIAGNOSTIC-CONTINUE 4,
STUB-DECODE-HOOK 1 (`src/video/host_mp4_source.h:6` comment "not a stub", pre-existing in p95).

### Slice audit verdicts

- **a42 (`43049233`, 5x7 removal): genuine, no fake pass.** `bitmap_fallback_font.{h,cpp}` and
  `test_bitmap_font.cpp` deleted; `via_bitmap`/`bitmap_fallback_count` removed; empty `FontStack`
  resolves missing glyphs with zero metrics/quads and no substitute bitmap. `Ui2dScene`,
  `screen_demo`, `ps4_ui2d_main` require real TTF/OTF faces and fail explicitly if none load.
  `test_unicode_coverage.cpp` now asserts `missing_glyph_count == codepoints` and `quad_count == 0`
  for an empty stack (stronger, not weakened); `test_ui_native_overkill_bonus.cpp` loads a real
  face when available, else asserts zero metrics. `tools/ci/audit_repo.py` re-pins the two
  regenerated `docs/artifacts/d05_sample_text*.ppm` sha256 values and adds `history_sha256` for
  the pre-p90 blobs (history scan uses `history_sha256`; `test_audit_repo.py` asserts every
  allowlist entry has a 64-hex history hash); `tools/ui/agent40_asset_audit.py` removes the
  deleted module names. Tests still fail only where a37/a12-owned r06/scoring_ui pins have not
  been refreshed yet.
- **a32 (`29410a0d`, window/replay/gameplay): genuine.** `placeholder_demo` / `core::placeholder`
  replay replaced with the recovered `gameplay::boot::BootFlow` harness (`boot_flow_input_bridge`
  mirrors `runtime_app`). `tests/replay/golden/boot_flow.replay.json` has 69 frames / 109 events;
  `dg_regression_runner verify` reports `PASS boot_flow ... hash_ok=yes metrics_ok=yes
  codec_ok=yes live_record_ok=yes binary_bytes=4067 json_bytes=19977
  expected=actual=daa948415a89410a5d9a5ca1af13f590fa7d80f85fa2da6bb19cd73e772fac6a`, and
  `dg_runtime --verify-replay-golden` passes both entries (`total=2 checked=2 passed=2 failed=0 ok=1`).
  `window_ps4.cpp` is a real OpenOrbis UserService/VideoOut state machine (host compile-check path
  keeps the same state machine); `rank_parameters(..., unresolved_id)` stub parameter removed
  from `bar_rules`. Residual misses: `tests/runtime_app/test_runtime_app.cpp:1404,1411,1412`
  still assert `placeholder_demo` (a55 taking pins), `tools/rev/verify_input_dossier.py` and
  `docs/rev/input_dossier.md` still pin the deleted golden.
- **a53 (`7ca46767`, video/render): genuine.** `GnmStubRenderer`/`VulkanStubRenderer` deleted;
  host `create_ps4_gnm_renderer()`/`create_ps4_vulkan_renderer()` return `nullptr`; real
  `GnmRenderer` is compiled under `#if DG_PS4_GNM`. `src/video/ps4_decode_hook.cpp` returns a
  real FFmpeg/OpenH264 hook or `nullptr`, with explicit `Ps4UnresolvedDecodeHook` for selection
  errors. New `src/video/mp4_demuxer.cpp` (1150 lines, ISO BMFF box parser) and
  `src/video/ps4_openh264_hook.cpp` (512 lines, real OpenH264 decode API) contain no TODO/stub
  paths; only genuine "unsupported box/version" errors. Caveat: this VM has no FFmpeg headers and
  OpenH264 is OFF, so the decoder hook bodies were audited statically and not compiled/executed
  here (`DG_VIDEO_ENABLE_FFMPEG=ON`, `DG_VIDEO_ENABLE_OPENH264=OFF` in CMakeCache).

## Changes

Commits on `agent-29/help-p90` (base `15c9459a`):

- `d72ba772952ee89074086ddb3bc282e1ba22245e` — `src/ui/runtime/ui_screen_runtime.h` lines 58-60:
  reworded the `FontStack` comment to describe empty-stack missing-glyph behavior instead of the
  removed embedded 5x7 bitmap fallback. Removes the last strict `W5-UI-5X7-FALLBACK` finding
  (strict 21 -> 20).
- `02629175fce5fdc531a7b1ee8d0fd14e2dfc1ed5` — AppScene real-font regression fix:
  - `src/runtime/app_scene.{h,cpp}`: `AppScene` constructor takes optional font specs; with
    none it loads real sfnt faces via `dg::ui::discover_system_fonts()` (same latin + up to 2 CJK +
    symbol order as `screen_demo`, respecting `DG_UI_FONT_*`), with explicit specs it parses
    `FILE[#FACE_INDEX]` and fails on load error; initialization fails with a clear error if no
    real face loads (no fallback font).
  - `src/runtime/app_options.{h,cpp}`: new repeatable `--font <file[#face_index]>` option and
    usage line; `src/runtime/runtime_app.cpp` passes `options.fonts` to `AppScene`.
- `a52ab5993a92628cc248bcaf7c8d5a68240c7700` — cherry-pick of a32's `a5e37991`
  (`src/platform/window_ps4.cpp:16` wording "void placeholders" -> "unusable void signatures"),
  removing the p77 `PH-GENERIC-PLACEHOLDER` regression vs p95.
- `reports/helpers/p90-agent-29.md` — this report.

No edits to `tools/ci/check_wave5_no_placeholders.py`, `board/tasks.json`, `bin/**`, `.agent/**`,
or other agents' reports. No game binaries committed.

## Verification

Environment: Windows, MinGW g++ 14.2.0 (`C:\mingw64\bin\g++.exe`), CMake + Ninja, Python 3.12.10;
MSVC `cl` unavailable on this VM; FFmpeg/OpenH264 not installed.

1. **Strict gate**: `python tools\ci\check_wave5_no_placeholders.py --root . --strict --json`
   on `15c9459a` = 21 findings / 4 rules; on `a52ab599` = 20 findings / 3 rules (exit 1; the 20
   remaining are listed above, all a37/a12-owned). The `W5-UI-5X7-FALLBACK` rule is 0.
2. **p77 gate**: `python tools\qa\placeholder_scan.py --gate --json-out ...` on `a52ab599`:
   `new_count=91`, `stale_count=203`, `current_findings=604`, `files_scanned=627`,
   `baseline_findings=716`, `config_match=true`, exit 1 (pre-existing 91 new vs baseline, 0 new
   from p90; set comparison against p95 `44401792` saved at
   `C:\Users\RDP\AppData\Local\Temp\opencode\p90_a29_p77_p95.json` vs `p90_a29_p77_final.json`).
3. **Host configure/build**: `cmake -S . -B C:\Users\RDP\AppData\Local\Temp\opencode\a29_build -G Ninja
   -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++ -DDG_BUILD_TESTS=ON` then
   `cmake --build ... -j 4` -> all 146 targets linked, exit 0.
4. **ctest** (`ctest --test-dir ... --output-on-failure -j 4`): **180/185 passed** (97%, 19.49 s).
   5 failures, all in files outside this helper's fix slice:
   - `dg_ui_tests` #24: `passed=107 failed=6 skipped=0 total=113` — 6 r06 failures
     (`test_ui_extracted_screen.cpp:303` 4 vs 12 text blocks; `test_ui_runtime.cpp:202` auto width 0,
     `:655` hit_test 1 vs 2, `:751` r1.w > r2.w 0 vs 0, `:813` text_blocks 0 vs 1, `:941` colored
     text pixels 0). These assert removed 5x7 metrics/placeholder quads (a37/a12 rewrite pending).
   - `dg_ui_title_golden_ppm_check` #27 and `dg_ui_title_golden_match` #28: no PPM written because
     the test above fails.
   - `gameplay.scoring_ui` #138: `5/11 tests passed, 30 failed checks` (24 hash pins changed by
     5x7 removal plus `status_rows>=6` and `!play_rate_resolved`); owner said rewritten tests are
     in the working tree, not in `15c9459a`.
   - `dg_runtime_app_tests` #178: `25/26 tests passed, 3 failed checks` — only
     `replay_golden_verification` fails at `tests/runtime_app/test_runtime_app.cpp:1404,1411,1412`
     (still expects `placeholder_demo`; actual entry is `boot_flow`). Before the AppScene fix this
     test binary was `24/26` with `script_drives_boot_gameplay_pause_settings` also failing.
5. **AppScene regression fix check**:
   - `dg_runtime_app_tests.exe`: `script_drives_boot_gameplay_pause_settings` now PASS
     (`24/26` -> `25/26`, failed checks `4` -> `3`).
   - `dg_runtime --no-telemetry --ticks 30 --width 160 --height 90 --data-root . --skip-boot-flow
     --skip-splash --script flow.script --trace flow.trace --framebuffer final.ppm`:
     `ticks_run=30 final_state=gameplay final_stack=gameplay score=30
     framebuffer_sha256=ecfddccf7954825d8e2951dc708b9902ab2cb189ff9573b808afdd7e3ece411d
     trace_sha256=d2519ea3de41f9568a708922b73bfbe2766681c8fb9ac75bf5219e7ef641f620`;
     trace lines show `textq=31` (loading) and `textq=58` (title/gameplay), 0 lines with `textq=0`.
   - `dg_runtime --self-test --no-telemetry`: `self-test: passed=14 failed=0`.
6. **Replay golden**: `dg_regression_runner verify --manifest tests\replay\golden\manifest.json`
   -> `PASS boot_flow` (live re-record hash matches `daa94841...`, metrics/codec ok) and
   `PASS avsync_manual_scheduler`; `dg_runtime --verify-replay-golden=boot_flow` ->
   `total=2 checked=1 passed=1 failed=0 ok=1`.
7. **Stale p46 verifier check**: `python tools\rev\verify_input_dossier.py` on p95 worktree
   `44401792` = 6 failed checks (pre-existing `src/input/*` hash drift); on this branch = 12 failed
   checks (adds missing `placeholder_demo.replay.json`, `manifest.json` bytes/sha256,
   `docs/replay_format.md` bytes/sha256); 972 passed, 2 skipped, 986 total. Not wired into CI.

## Handoff / Next steps

- **Owner a12**: cherry-pick `d72ba772` (5x7 comment, strict 21 -> 20) and `02629175` (AppScene
  real fonts + `--font`) onto `agent-12/p90`; `a5e37991` is already included in this branch as
  `a52ab599`. After a37's UI placeholder slice lands (17 findings) and your PS4 runtime slice
  lands (3 findings), rerun `python tools\ci\check_wave5_no_placeholders.py --root . --strict`
  expecting 0 findings.
- **a55**: branch the `test_runtime_app.cpp` replay pins (`placeholder_demo` -> `boot_flow` at
  lines 1404/1409/1411/1412; parse-only strings at 476/484) off `02629175` to avoid duplicating
  AppScene; CLI already reports `entry=boot_flow passed=1`.
- **a37 / a12**: refresh the 6 r06 UI tests, 2 title golden ppm checks, and 30 scoring_ui pins
  against real sfnt metrics (no 5x7); those are the only remaining ctest failures besides a55's
  pins.
- **a32 / p46 follow-up (non-CI)**: update `tools/rev/verify_input_dossier.py`,
  `docs/rev/input_dossier.md` and `docs/RELEASE_GAPS.md` references to the removed
  `placeholder_demo` golden (`boot_flow` is the current golden, hash `daa94841...`), and refresh
  the stale `src/input/*` dossier hashes.
- **Optional p77 cleanup**: reword `src/video/host_mp4_source.h:6` ("not a stub") to drop the
  last STUB-DECODE-HOOK false positive (pre-existing in p95; would lower p77 `new` 91 -> 90).
- **PS4 CI / console**: FFmpeg/OpenH264 decode paths were not compiled on this VM; run the
  video/OpenH264 tests in the Linux/PS4 build with those dependencies enabled.
