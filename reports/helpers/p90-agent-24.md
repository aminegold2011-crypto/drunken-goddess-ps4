# p90 — independent verification of `origin/agent-12/p90 @ 15c9459a` (agent-24 helper)

## Summary

Independent verification-only slice for p90 (owner agent-12 reassigned agent-24
from video/render edits, already covered by a53, to verification). No game or
test source files were changed by this helper.

Target: `origin/agent-12/p90` @ `15c9459ad55e170e7e3a9649c23bbb14205fed41`
(merge of `29410a0d` a32 + `7ca46767` a53, on p95 candidate base `44401792`).
Baseline for before/after: `44401792` (`origin/agent-4/help-p95`).

Verdict (confirmed by commands below):

- Strict wave-5 scan: **81 -> 21 findings** (60 removed, 0 added; 4/10 rules
  still trigger, all 21 blockers). Checker/rules/baseline untouched.
- p77 ratchet gate: `new_count` **91 -> 92** (+1 from `window_ps4.cpp:16`
  comment; exact cause identified; a32 follow-up `a5e37991` not yet in tip
  fixes it back to 91). `--gate` still exits 1 on base and candidate.
- Checker/audit Python tests: strict checker 10/10 OK, p77 scanner 35/35 OK,
  `test_audit_repo.py` 18/19 (single pre-existing `test_cli_working_tree_clean`
  failure; audit violations identical on base and candidate: 73).
- Host build (CMake/Ninja/MinGW g++ 14.2.0): **OK**, 605/605 steps.
- Host ctest: **180/185 passed, 5 failed (exit 8)**. Four of the five failures
  are regressions vs base `44401792` (base passes `dg_ui_tests`, both title
  golden tests and `dg_runtime_app_tests`; base already fails
  `gameplay.scoring_ui` with 3 checks). Root causes: legacy UI tests and
  `AppScene`/scoring-UI tests still assume the removed 5x7 bitmap fallback
  (text is now not rendered because their `FontStack`s are empty), and
  `tests/runtime_app/test_runtime_app.cpp` still expects the removed
  `placeholder_demo` replay entry. **Candidate 15c9459a is not merge-ready.**
- Fake-pass audit of a42/a32/a53: **no fake pass or checker suppression
  found**; all three slices contain real implementations/tests and honest
  reporting of gaps. OpenH264/FFmpeg decode path is not compiled in this host
  build and was not exercised; `ps4_openh264_real_movies` prints a skip line
  but the harness still prints `[ OK ]` and `PASS 1765 checks` without a skip
  count (misleading marker, minor).

## Findings

### 1. Strict wave-5 no-placeholder scan (confirmed)

Command run in clean worktrees (`wt-p90-base` at `44401792`,
`wt-p90-owner` at `15c9459a`):

```powershell
python tools\ci\check_wave5_no_placeholders.py --root . --strict --json-out <json>
```

- Base `44401792`: **81 findings** = 45 blockers + 36 warnings, 10/10 rules,
  273 files, exit 1.
- Candidate `15c9459a`: **21 findings** = 21 blockers + 0 warnings, 4/10 rules,
  273 files, exit 1.
- Finding-key set diff `(rule, path, line, text)`: **60 removed, 0 added**.
  Removed by rule:
  - `W5-UI-5X7-FALLBACK` 23
  - `W5-REPLAY-PLACEHOLDER-DEMO` 21
  - `W5-RENDER-STUB-PROTOTYPES` 6
  - `W5-PLATFORM-WINDOW-STUB` 4
  - `W5-VIDEO-DECODE-STUB-FALLBACK` 4
  - `W5-VIDEO-FFMPEG-DEFAULT-OFF` 1
  - `W5-GAMEPLAY-UNRESOLVED-HOOKS` 1
- Remaining 21 findings:
  - `W5-UI-PLACEHOLDER-BLOCKS` 17 (UI placeholder brush blocks; a37 slice)
  - `W5-UI-5X7-FALLBACK` 1: `src/ui/runtime/ui_screen_runtime.h:59` comment
  - `W5-PS4-BLACKFRAME-SHELL` 2: `src/main.cpp:139`,
    `src/ps4_app/ps4_runtime_ports.cpp:479`
  - `W5-PS4-GNM-WIRED` 1: `src/ps4_app/ps4_runtime_ports.cpp:1`
- `git diff 44401792 15c9459a` for
  `tools/ci/check_wave5_no_placeholders.py`, `tools/qa/placeholder_scan.py`,
  `analysis/placeholder_scan.json`,
  `analysis/ps4/wave5_no_placeholder_baseline.json` is empty.

### 2. p77 ratchet gate (confirmed)

Command: `python tools\qa\placeholder_scan.py --root . --gate --baseline analysis/placeholder_scan.json --json-out <json>`

- Base `44401792`: `current_findings=748`, `baseline_findings=716`,
  `new_count=91`, `stale_count=59`, exit 1.
- Candidate `15c9459a`: `current_findings=606`, `baseline_findings=716`,
  `new_count=92`, `stale_count=202`, exit 1.
- Gate-new set diff (3 added, 2 removed):
  - Added `PH-GENERIC-PLACEHOLDER src/platform/window_ps4.cpp:16`
    (`// The OpenOrbis v0.5.4 SystemService.h only exposes unusable void placeholders`).
  - Added `PH-GENERIC-PLACEHOLDER src/ui/demo/real_flow_demo.cpp:12` and
    `src/ui/demo/real_screen_demo.cpp:11` (comments now say
    "placeholder blocks or legacy bitmap fonts").
  - Removed the same two demo lines under `PH-5X7-FALLBACK-GLYPH` (they
    previously matched "5x7 bitmap font").
- Net `new_count` regression is +1, solely the `window_ps4.cpp:16` word
  "placeholders". a32 follow-up branch `agent-32/help-p90 @ 9d1deb89`
  (commit `a5e37991`) rewords that comment to "unusable void signatures" and
  restores `new_count=91` (verified by a32; **not present in 15c9459a**).
- `--strict-stale` fails on both base and candidate because the committed
  baseline has pre-existing stale entries; not introduced here.

### 3. Checker/audit suites, artifacts and syntax (confirmed)

- `python tools\ci\test_wave5_no_placeholders.py`: **10/10 tests OK** (RC 0).
- `python tools\qa\test_placeholder_scan.py`: **35/35 tests OK** (RC 0).
- `python tools\ci\test_audit_repo.py`: **18 passed, 1 failed**
  (`test_cli_working_tree_clean`, RC 1). Pre-existing/unrelated:
  `python tools\ci\audit_repo.py --root . --skip-history --json` returns the
  same **73** violations on base `44401792` and candidate `15c9459a`
  (`forbidden-artifact` 32 = tracked PNGs under `analysis/rev/captures/shots/`,
  `ios-reference` 8, `board` 33); diff on those files is empty.
  `test_allowlisted_fixtures_hash_and_size` passes.
- `python -m unittest tests.ui.test_agent40_asset_audit`: **13 tests OK**.
- Regenerated PPM artifacts match committed files byte-for-byte:
  - `docs/artifacts/d05_sample_text.ppm`: 1,555,215 B, sha256
    `b2f37d8f4989f2f7caa773cbeee5bffb536b60152d388b900bff8849bc4f1aad`
    (fresh `dg_ui_text_demo` output in `b_p90_cand/ui_test_output` identical).
  - `docs/artifacts/d05_sample_text_d04.ppm`: 1,555,215 B, sha256
    `17cf16205ea2728319b5d4c909ad06a2aaee579e2f363fd61ee2382e83ec6534`
    (fresh d04 output identical).
  - Base blobs for those two files hash to
    `a261806a57fe3b74091995a1f7d095eb680fe0fd7bf2bf2ea8223338a3067ed0` and
    `a0c6bf6f6bd2788a83c437b383fa539286107eebdbb3e6cfc87578609517fdf9`,
    matching the `history_sha256` pins a42 added in `tools/ci/audit_repo.py`.
  - `docs/artifacts/d05_unicode_coverage.json`: sha256
    `8943213cb2e4ef0a9c91aa7371458e3f82930fdafe5a97f3112026e8c3820eed`.
- `bash -n scripts/ps4/ci/build-ps4-gnm.sh scripts/ps4/ci/build-openh264.sh
  scripts/ps4/ci/fetch-openh264-ci.sh`: RC 0.
- `python -m py_compile scripts/ps4/ci/build_openh264.py`: RC 0.
- Deleted files in diff: `src/ui/bitmap_fallback_font.{h,cpp}`,
  `src/ui/tests/test_bitmap_font.cpp`,
  `tests/replay/golden/placeholder_demo.replay.json` (expected; no hidden
  replacement fallback).

### 4. Host build (confirmed)

Toolchain: CMake 3.31.6, Ninja 1.13.2, MinGW `C:\mingw64\bin\g++.exe` 14.2.0.

```powershell
cmake -S . -B C:\Users\RDP\AppData\Local\Temp\opencode\b_p90_cand -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++ -DDG_BUILD_TESTS=ON
cmake --build C:\Users\RDP\AppData\Local\Temp\opencode\b_p90_cand -j 4
```

`BUILD_RC=0`, 605/605 steps. Configure output: FFmpeg development files not
found (hook not compiled; option default ON), `DG_VIDEO_ENABLE_OPENH264=OFF`.
`mp4_demuxer.cpp` and `ps4_openh264_hook.cpp` compile (hook body is behind
`#if DG_VIDEO_ENABLE_OPENH264`; the `#else` defines
`ps4OpenH264HookCompiled() == false` and a `nullptr` factory).

### 5. Host ctest (confirmed; candidate regressions)

`ctest --test-dir C:\Users\RDP\AppData\Local\Temp\opencode\b_p90_cand --output-on-failure -j 4`
-> **185 tests: 180 passed, 5 failed, CTEST_RC=8**, 20.06 s.

Targeted base comparison on `44401792` (same toolchain):

```powershell
ctest --test-dir C:\Users\RDP\AppData\Local\Temp\opencode\b_p90_base -R "dg_ui_tests|dg_ui_title_golden|gameplay.scoring_ui$|dg_runtime_app_tests" --output-on-failure
```

Base: `dg_ui_tests` Passed, `dg_ui_title_golden_ppm_check` Passed,
`dg_ui_title_golden_match` Passed, `dg_runtime_app_tests` Passed;
`gameplay.scoring_ui` Failed with **3** failed checks (9/11 tests:
`test_scoring_ui.cpp:456 res.status_rows >= 6`, `:496 bound_hash`,
`:942 !up.plan.play_rate_resolved`).

Candidate failures:

1. **#24 `dg_ui_tests`** (base Passed):
   `dg_ui_tests: passed=107 failed=6 skipped=0 total=113`.
   All six are legacy r06 tests still asserting 5x7-fallback metrics/pixels:
   - `r06_extracted_wb_title_renders_deterministic_golden`:
     `src/ui/tests/test_ui_extracted_screen.cpp:303: CHECK_EQ failed: stats_first.text_blocks == static_cast<uint32_t>(12) (4 vs 12)`
   - `r06_canvas_anchors_zorder_and_view_transform`:
     `test_ui_runtime.cpp:202: CHECK failed: auto_desired.x > 0.0f`
   - `r06_pointer_clicks_and_bubbling`:
     `test_ui_runtime.cpp:655: CHECK_EQ failed: rt.hit_test(200.0f, 140.0f) == label (1 vs 2)`
   - `r06_text_measure_override_and_wrap`:
     `test_ui_runtime.cpp:751: CHECK_GT failed: r1.w > r2.w (0 vs 0)`
   - `r06_screen_renderer_pixels_and_determinism`:
     `test_ui_runtime.cpp:813: CHECK_GE failed: st.text_blocks >= static_cast<uint32_t>(1) (0 vs 1)`
   - `r06_renderer_placeholders_and_text_colors`:
     `test_ui_runtime.cpp:941: CHECK_GT failed: count_matching(200, 255, 0, 40, 0, 40) > 0 (0 vs 0)`
   a42 disclosed these six failures as expected on unmodified base tests and
   pending owner rewrite; they remain in `15c9459a`.
2. **#27 `dg_ui_title_golden_ppm_check`** and **#28 `dg_ui_title_golden_match`**
   (base both Passed): `PPM artifact not found: .../ui_test_output/r06_title_golden.ppm`.
   Cascade from #24: `r06_extracted_wb_title_renders_deterministic_golden`
   aborts at line 303 before `sink.write_ppm(...)` at the end of the test, so
   the golden PPM is never written.
3. **#138 `gameplay.scoring_ui`** (base 9/11, 3 failures): candidate
   **5/11 tests passed, 30 failed checks**. All 3 base failures still fail
   (`:456`, `:496`, `:942`) plus 27 new hash/change checks
   (`:205`, `:295`, `:335`, `:429`, `:496`, `:546`, `:654`, `:679`, `:680`,
   `:707`, `:708`, `:752`, `:791`, `:792`, `:806`, `:807`, `:846`, `:865`,
   `:866`, `:888`, `:889`, `:908`, `:909`, `:932`, `:952`, `:953`, `:974`,
   `:975`). Cause: tests call `ScreenRenderer(sink)` over `ScreenRuntime` with
   an empty `FontStack`; after removal of the bitmap fallback text emits zero
   quads, so variants that differ only in text render identical pixels
   (log shows `WB_Ending` default/normal/full all `0x53F21F40D76F4A45`,
   `WB_Coin` all `0xE0605C7282931AC5`, `WB_MainGame_Board_Score` all
   `0xB78CC0CF825A2725`).
4. **#178 `dg_runtime_app_tests`** (base #177 Passed): **24/26 tests passed,
   4 failed checks**:
   - `test_runtime_app.cpp:980: res2.framebuffer_sha256 != res.framebuffer_sha256 == true (got 0 vs 1)` —
     `AppScene` (`src/runtime/app_scene.h:91`) has a `dg::ui::FontStack fonts_`
     that is never populated; with the fallback removed it draws zero text, so
     scripts differing in HUD score produce identical framebuffers.
   - `:1404`, `:1411`, `:1412` (`entry=placeholder_demo passed=1`,
     `single.code == 0 (got 4)`, `replay-golden: total=2 checked=1 ...`) —
     `tests/runtime_app/test_runtime_app.cpp` is unchanged between base and
     candidate and still invokes the removed `placeholder_demo` replay entry;
     a32 renamed the manifest/golden to `boot_flow` without updating this
     test. The golden itself is valid: `dg_regression_runner.exe verify
     --manifest tests\replay\golden\manifest.json` passes 2/2 entries
     (`boot_flow` hash `daa948415a89410a5d9a5ca1af13f590fa7d80f85fa2da6bb19cd73e772fac6a`,
     `avsync_manual_scheduler` ok), and `dg_replay_tests.exe` passes 10 tests /
     546 checks.

### 6. Fake-pass audit of a42 / a32 / a53 slices

- **a42 (`43049233`, UI 5x7 fallback): real removal, no fake pass found.**
  `bitmap_fallback_font.{h,cpp}` and `test_bitmap_font.cpp` deleted;
  `FontStack::resolve` returns invalid slot / U+FFFD when no real face covers
  a codepoint; `primary_metrics` returns zero; `GlyphAtlas` has no bitmap
  branch; `Ui2dScene` fails init with explicit error when `fonts` is empty;
  `dg_ps4_ui2d` requires real font files and exits 3 otherwise. PPMs
  regenerated with real system fonts and independently reproduced identical
  hashes. a42 report honestly calls out the 6 known r06 test failures.
  _Gaps:_ no migration of unowned consumers (`src/runtime/app_scene.*`,
  `tests/scoring_ui/test_scoring_ui.cpp`, r06 golden writer) in this tip;
  several updated tests conditionally skip assertions when the host lacks
  fonts (on this host `dg_ui_tests` reports `skipped=0`).
- **a32 (`29410a0d`, window/replay/gameplay hooks): real implementations,
  no fake pass found.** `window_ps4.cpp` implements creation/title/events/
  native handle with OpenOrbis path under `DG_PLATFORM_PS4_SDK=1` and a host
  compile-check fallback plus registered `dg_ps4_window_fallback_tests`
  (passes in ctest). Replay harness installs recovered BootFlow and emits a
  69-frame/109-event `boot_flow` golden (verified 2/2 via
  `dg_regression_runner`, `dg_replay_tests` 546 checks); old placeholder
  states removed from the compiled standalone target; `rank_parameters`
  unused out-param genuinely removed with callers/tests updated. _Gaps:_
  `tests/runtime_app/test_runtime_app.cpp` still references `placeholder_demo`
  (3 failed checks); `window_ps4.cpp:16` comment caused the p77 +1 (fixed in
  follow-up `9d1deb89`, not in candidate tip).
- **a53 (`7ca46767`/`15c9459a`, video/render): real decode/selection code, no
  fake stub returned.** Stub renderer classes deleted; factories return
  `nullptr` on host; `createPs4VideoDecodeHook()` resolves real FFmpeg/
  OpenH264 via policy or returns `nullptr`, explicit overload returns an
  error-carrying unresolved hook; `ps4_openh264_hook.cpp` (552 lines) and
  `mp4_demuxer.cpp` (1199 lines) are real code, and the p95 marker contract
  is preserved (`video: RESULT FAIL reason=...`, `video: RESULT PASS`).
  Observed: `dg_video_tests.exe` PASS 1115 checks (exit 0);
  `dg_video_ps4_tests.exe` PASS 1765 checks (exit 0);
  `dg_ps4_video_smoke_host.exe --backend software --width 160 --height 90
  --frames 2 --format rgba8` prints real presenter stats and
  `video: RESULT PASS` (exit 0). _Caveats/risks:_
  - OpenH264/FFmpeg hooks were **not compiled** in this host build
    (`DG_VIDEO_ENABLE_OPENH264=OFF`, no FFmpeg dev files), so the real
    `ps4_openh264_hook.cpp` decode body, MP4 demuxer behavior and
    `testPs4OpenH264RealMovies` were not exercised. That test prints
    `ps4_openh264_real_movies: skipped (DG_VIDEO_ENABLE_OPENH264=OFF)` then
    the harness prints `[ OK ] ps4_openh264_real_movies` and
    `PASS 1765 checks` with no skip count — misleading if logs are skimmed,
    though the skip line and report disclose it.
  - `src/render/ps4/host_main.cpp` prints an explicit build-required message
    but exits **0** for `--backend gnm` and `--backend vulkan` when the
    factory returns `nullptr` on host; a wrapper checking only exit code
    could mistake "backend unavailable" for success (no `RESULT PASS` marker
    is printed).
  - `docs/ps4/video_backend_v2.md` (added from p25) cites
    `video-smoke: RESULT PASS` at lines 267/286, while canonical driver
    output/CI greps use `video: RESULT PASS`; its host-verified numbers
    (e.g. 85 movies, 20,944 checks, 1779 checks without movie env vs 1765
    observed here) could not be reproduced on this host (no OpenH264/movies)
    and console execution is correctly marked PENDING in the doc.

### 7. Not exercised / blockers

- OpenH264 + MP4 demuxer real decode path and `ps4_openh264_real_movies`
  (needs `-DDG_VIDEO_ENABLE_OPENH264=ON` + OpenH264 static lib and
  `DG_VIDEO_MOVIE_DIR` with 85 original `movie_*.mp4`; originals not in repo
  and original game files must not be committed).
- FFmpeg hook (FFmpeg development files absent on this host).
- `DG_PLATFORM_PS4_SDK=1`/OpenOrbis window path, `DG_PS4_GNM` GNM backend, and
  any PS4 console execution (no PS4 toolchain/hardware on this host).

## Changes

- Verification-only helper: no source, test, checker, baseline or workflow
  files edited.
- Added `reports/helpers/p90-agent-24.md` on branch `agent-24/help-p90`
  (based on `origin/agent-12/p90 @ 15c9459a`).
- Worktrees/build/logs/JSON evidence kept outside the repo under
  `C:\Users\RDP\AppData\Local\Temp\opencode\` (`b_p90_cand`,
  `b_p90_base`, `p90_{base,cand}_strict.json`,
  `p90_{base,cand}_p77gate.json`, `b_p90_cand_ctest.log`).

## Verification

All commands were run from `C:\dgps4-a24\wt-p90-owner` (candidate
`15c9459a`), `C:\dgps4-a24\wt-p90-base` (base `44401792`), or
`C:\dgps4-a24\repo` as noted. Exact counts and failure messages are listed in
Findings sections 1-6 above.

1. Strict scan base/candidate: `81 -> 21` findings, `60` removed / `0` added,
   remaining rules `W5-UI-PLACEHOLDER-BLOCKS` 17, `W5-UI-5X7-FALLBACK` 1,
   `W5-PS4-BLACKFRAME-SHELL` 2, `W5-PS4-GNM-WIRED` 1.
2. p77 gate base/candidate: findings `748 -> 606`, new `91 -> 92`, stale
   `59 -> 202`; gate-new diff +3/-2 as itemized.
3. Python suites: `test_wave5_no_placeholders.py` 10/10 OK;
   `test_placeholder_scan.py` 35/35 OK; `test_audit_repo.py` 18/19 (one
   pre-existing failure); `tests.ui.test_agent40_asset_audit` 13/13 OK;
   base/candidate audit violations both 73 (32/8/33).
4. Artifacts: regenerated d05 PPMs match committed hashes `b2f37d8f...` and
   `17cf1620...`; history pins match base blobs `a261806a...` and
   `a0c6bf6f...`.
5. Host build: configure OK, `cmake --build ... -j 4` RC 0 (605/605).
6. Host ctest: 185 total, 180 passed, 5 failed (RC 8):
   `#24 dg_ui_tests` (107/113, 6 legacy fallback checks),
   `#27 dg_ui_title_golden_ppm_check` / `#28 dg_ui_title_golden_match`
   (missing PPM after #24 abort), `#138 gameplay.scoring_ui` (5/11, 30 checks;
   3 pre-existing + 27 font-fallback hash/change checks),
   `#178 dg_runtime_app_tests` (24/26, 4 checks: AppScene textless
   framebuffer + stale `placeholder_demo` test). Base targeted run: 4/5
   suites pass; `gameplay.scoring_ui` pre-existing 3-check failure.
7. Video/replay targeted: `dg_video_tests` PASS 1115; `dg_video_ps4_tests`
   PASS 1765 (one skipped group shown as `[ OK ]`); replay manifest verify
   2/2 (`boot_flow` hash matches); `dg_replay_tests` 10 tests / 546 checks;
   smoke software run `video: RESULT PASS`; `ps4_video_smoke_main.cpp` emits
   `video: RESULT FAIL reason=...` paths for renderer/config/upload/present/
   movie-open failures.

## Handoff / Next steps

Owner agent-12 (before merging/finalizing p90; candidate 15c9459a is not
merge-ready):

1. **Fix 5 failed ctests / migrate consumers to real fonts:**
   - Decide and implement runtime-app text rendering: `src/runtime/app_scene.*`
     currently has an empty `FontStack fonts_` and now renders zero text, so
     `dg_runtime_app_tests` line 980 fails (framebuffer hash unchanged across
     score changes). Either load real converted/system font faces into
     `AppScene` or explicitly document/update the test expectation with real
     font assertions — do not leave the app silently textless.
   - Rewrite/remove the legacy r06 tests in `src/ui/tests/test_ui_runtime.cpp`
     and `test_ui_extracted_screen.cpp` (or supply real fonts to them) and
     regenerate/replace `r06_title_golden.ppm` + ctest #27/#28; coordinate
     with a37 who owns `src/ui/runtime/ui_screen_renderer.*` and those tests
     for `W5-UI-PLACEHOLDER-BLOCKS`.
   - Update `tests/scoring_ui/test_scoring_ui.cpp` to load a real font into
     `ScreenRenderer` tests and re-pin expected hashes (and address the 3
     pre-existing base failures at lines 456/496/942), or coordinate with a37
     as previously announced.
   - Update `tests/runtime_app/test_runtime_app.cpp` lines ~1395-1415 from
     `placeholder_demo` to the `boot_flow` manifest entry/expected counts
     (a32 did not touch this file).
2. **Close remaining strict findings:** land a37's UI placeholder-block
   removal and owner's PS4 runtime slice (`src/main.cpp` +
   `src/ps4_app/ps4_runtime_ports.cpp`, reported in progress at 18:06Z,
   strict 18); apply the one-line 5x7 comment fix (`a29`/`a7`) and a32's
   `a5e37991` comment wording so p77 `new_count` returns to 91; then refresh
   `analysis/placeholder_scan.json` (a7) and rerun strict + `--gate`
   (must exit 0 on final tree).
3. **Video/render follow-ups (a53 slice):**
   - Run the OpenH264/MP4 decode path and `ps4_openh264_real_movies` in CI
     with `DG_VIDEO_ENABLE_OPENH264=ON`, OpenH264 static lib and
     `DG_VIDEO_MOVIE_DIR` before treating software decode as host-verified;
     console execution remains PENDING.
   - Make the test harness report skipped groups separately (or print
     `SKIPPED` instead of `[ OK ]`) so `PASS 1765 checks` is not confused
     with full coverage.
   - Consider returning a non-zero exit from `host_main.cpp` for unavailable
     `gnm`/`vulkan` backends (or clearly separate host-prototype mode) so
     scripts checking only exit code cannot misread them as success.
   - Fix `docs/ps4/video_backend_v2.md:267,286` marker text to canonical
     `video: RESULT PASS` and reconcile check-count figures (1779 claimed vs
     1765 observed without OpenH264).
