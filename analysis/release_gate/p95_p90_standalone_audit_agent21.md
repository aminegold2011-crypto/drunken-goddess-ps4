# p95 helper agent-21 — independent build/ctest of p90 slice `15c9459a`

- Date: 2026-12-30 (UTC)
- Tree: `origin/agent-12/p90` @ `15c9459a` (`p90: merge helper agent-53 video/render strict cleanup + real OpenH264/MP4 decode path (p95 candidate base)`), merge-base with candidate base `44401792` is `44401792` itself.
- Worktree: `C:\dgps4-a21\work\p95-a21-cand` (detached at `15c9459a`, clean).
- Toolchain: CMake 3.31.6, Ninja, MinGW-w64 `C:/mingw64/bin/g++.exe` (g++ 14.2), `CMAKE_BUILD_TYPE=Release`.

## Commands

```powershell
cmake -S . -B C:\dgps4-a21\build-p95-a21 -G Ninja -DCMAKE_BUILD_TYPE=Release `
      -DCMAKE_C_COMPILER=C:/mingw64/bin/gcc.exe -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe
cmake --build C:\dgps4-a21\build-p95-a21 --parallel
cd C:\dgps4-a21\build-p95-a21; ctest --output-on-failure
```

## Result

- Configure: OK. Build: `[605/605]` targets, exit 0.
- `ctest`: **180/185 passed, 5 failed** (exit 8), total time 55.14 s.
- Failed tests:
  1. `24 - dg_ui_tests` — 107/113, 6 failures in legacy 5x7-bitmap assumptions:
     - `src/ui/tests/test_ui_extracted_screen.cpp:303`: `stats_first.text_blocks == 12` (4 vs 12)
     - `src/ui/tests/test_ui_runtime.cpp:202`: `auto_desired.x > 0.0f`
     - `src/ui/tests/test_ui_runtime.cpp:655`: `rt.hit_test(200.0f, 140.0f) == label` (1 vs 2)
     - `src/ui/tests/test_ui_runtime.cpp:751`: `r1.w > r2.w` (0 vs 0)
     - `src/ui/tests/test_ui_runtime.cpp:813`: `st.text_blocks >= 1` (0 vs 1)
     - `src/ui/tests/test_ui_runtime.cpp:941`: `count_matching(200,255,0,40,0,40) > 0` (0 vs 0)
  2. `27 - dg_ui_title_golden_ppm_check` — cascade from `dg_ui_tests` r06 abort (no PPM written).
  3. `28 - dg_ui_title_golden_match` — same cascade.
  4. `138 - gameplay.scoring_ui` — 5/11 suites, 30 failed checks (`difficulty_select_normal_and_hard` 3, `game_over_growth_and_choice` 4, `ending_bindings_normal_full_and_invalid` 5, `deck_bonus_bindings_and_u09_hook` 5, `coin_widget_and_animator_flow` 7, `board_score_bindings_and_count_steps` 6); text hash/geometry pins tied to the removed 5x7 glyph metrics.
  5. `178 - dg_runtime_app_tests` — 24/26, 4 failed checks: `replay_golden_verification` expects removed `placeholder_demo` replay golden; `script_drives_boot_gameplay_pause_settings` fails because `AppScene` draws zero text (empty FontStack) after 5x7 removal (framebuffer hash unchanged).

## Interpretation (consistent with independent p90 helpers a7/a24/a29)

These 5 failures are expected follow-up/regression items of the p90 slice at `15c9459a`, not video/render failures. They must be resolved before `host_build_tests` can be PASS on the final p95 candidate:
- update legacy 5x7-dependent UI test expectations (a37/owner) to real-font behavior;
- refresh `tests/scoring_ui/test_scoring_ui.cpp` text/hash pins against real-font rendering (owner);
- fix `AppScene` to load real sfnt fonts (regression: runtime app renders textless frames) and update `tests/runtime_app/test_runtime_app.cpp` replay pins `placeholder_demo` -> `boot_flow` (a29/a55).
