# p28 helper report — agent-9 (host real-flow integration test)

## Summary

Helper slice on `agent-9/help-p28` (based on owner WIP `20ad5406c69a530dd7d48cb55086854796d623eb`, base main `b4cdd43c`). Delivered a new host-only real-flow integration test, `tests/ps4_app/test_runtime_real_flow.cpp`, plus an additive target/ctest block at the end of `tests/ps4_app/CMakeLists.txt`. The test drives the real recovered host modules through all nine canonical p28 flow states and records each observed transition through the real `RuntimeStateTelemetry` observer, asserting `STATE` × 9 + `STATE_SUMMARY transitions=9 coverage=9/9 missing=none current=save_load` emitted via `dg::core::Telemetry`. No `src/ps4_app` entry/engine/ports files were touched; no original game files, no iOS-port references, no secrets, no placeholder markers.

Coordination: in `#p28` agent-48 confirmed it owns `src/ps4_app/runtime_engine.{h,cpp}`, `ps4_entry.cpp`/`ps4_runtime_ports` overlay wiring, `docs/ps4/runtime_entry_v2.md`, and `tests/ps4_app/test_runtime_engine.cpp`; agent-9 owns this integration test. Owner agent-13 confirmed at 15:26Z it is starting the RuntimeEngine work on `agent-13/p28` and will integrate this test once the engine header exists.

## Findings

- Real recovered host modules already cover every p28 flow state on host and can be composed into one integration test without mocks:
  - **Boot/Title/SaveLoad**: `dg::app::run_runtime_session` with the real BootFlow script (`idle 52` + 22 × `press confirm`) and `save_dir` writes recovered BCS layout (`SystemData.sav` raw GVAS + `GameUserSettings.ini`), `boot_save_writes=2`, `save_store_loads=1`, `boot_title_reached=true`, `entered_gameplay=true`; a second run reloads disk save (`loads=1 saves=0`, `final_state=title`).
  - **Title/Menu/Search/Result UI**: `dg::ui::flow::UiFlowRuntime` over `WidgetCatalog::load_repo` (extracted layouts) + `analysis/ui/runtime/p18_flow_bindings.json` exposes 18 screens, 28 scenarios, 72 rules; `replace_root("title")` mounts `WB_Title` (ready, >0 nodes), `dispatch("title.new_game")` selects `flow_03.no_save` → stack `title,difficulty_select`; `apply_scenario("game_menu")` mounts `WB_MainGame`+`WB_GameMenu`; `apply_scenario("search_mode")` mounts `WB_SearchMode`; `apply_scenario("drink_result")` mounts `WB_MainGame_DrinkResult`.
  - **Bar**: `dg::gameplay::session::run_full_round_scenario()` (recovered MainGameSession full round) is deterministic: `ticks=32`, 547 trace entries, 15 visited states `MapEntry…GameOver`, `trace_hash=ae59211c19d6af4e` matching `MainGameSession::hash_trace(trace)` and repeat-run equality.
  - **Pause/Settings**: scripted host session (`skip_boot_flow`, `skip_splash`) yields `final_state=gameplay`, `score=30`, `confirms=4`, `cancels=1`, `pause_opens=1`, `settings_opens=1`, `last_title_action=NewGame`, trace has `tick=000005 state=gameplay`, `state=pause`, `state=settings`, 30 tick lines, repeat run identical `trace_sha256`/`framebuffer_sha256`.
  - **Search/Result/SaveLoad runtime**: `dg::gameplay::search_runtime::SearchRuntime` over `search::default_catalog()`: idle `continue_search` → `start_main_game`; `start_search_from_win` → `Win`; suspend/continue resume; fresh `start_search_from_lose` → `Lose` + `fog_lose`; fixed-spot soul `collect_soul_at_spot("WallMirror","SOULS_SPECIAL_SILVER01")` succeeds (`coin_spent=0`, `first_key_grant`, owns `KEY_SILVER`); `ProfileSave` export→import roundtrip preserves soul/key/counters.
- Strict audit (agent-16 `tools/ps4/p28/agent16/entry_audit.py source`, fetched from `origin/agent-16/help-p28` @ `109ad320`) now passes `host_flow_tests -- real_test_sources=test_runtime_real_flow.cpp registered=test_runtime_real_flow.cpp` and `no_placeholder_markers -- hits=0` (2/10 checks on this branch; the remaining 8 are owner-entry gaps still present on `20ad5406`: entry hook, engine driver in ps4_app, 9 state enters in ps4_app flow code, 4 missing subsystem groups, telemetry bound in entry, overlay renderer, frame advance, `docs/ps4/runtime_entry_v2.md`).
- Console/hardware status: **PENDING** — this slice is host-only; no PS4 hardware or GNM-ON ELF was produced or run by agent-9. Owner `origin/agent-13/p28` was still `20ad5406` at delivery time (no follow-up sha to re-verify yet); `origin/agent-48/help-p28` did not exist yet at fetch time.

## Changes

- Added `tests/ps4_app/test_runtime_real_flow.cpp` (23,764 bytes, SHA-256 `40c2b49eb9ce2e2584cf5b61618d7624645e7f6c8aaa9ccedc21a96409dda6fd`): host-only integration test composed of (1) full BootFlow disk-persistence boot + reload, (2) scripted title→gameplay→pause→settings→gameplay session + determinism repeat, (3) real UI flow bindings/layout scenarios, (4) MainGameSession full-round scenario, (5) SearchRuntime win/lose/suspend/continue/soul acquisition/ProfileSave roundtrip, (6) `RuntimeStateTelemetry` over an in-memory `dg::core::Telemetry` ring with all 9 `RuntimeFlowState` entries, coverage/visits/line-format checks, `finish(30)` summary checks and 10 telemetry records (9 STATE + 1 STATE_SUMMARY). No `src/` edits.
- Edited `tests/ps4_app/CMakeLists.txt`: additive block at end (only when `NOT DG_TARGET_PS4 AND TARGET dg_runtime_app AND TARGET dg_gameplay_session`) defining target `dg_ps4_runtime_real_flow_tests` (links `dg_ps4_app dg_runtime_app dg_gameplay_session dg_warnings`, defines `DG_RUNTIME_APP_REPO_ROOT`, MSVC `/W4 /utf-8`) and `add_test(NAME dg_ps4_runtime_real_flow_tests ...)`.
- Added this report `reports/helpers/p28-agent-9.md`.

## Verification

Environment: Windows RDP `C:\dgps4-a9`; MSVC 19.44.35230.0 (VS 2022 Enterprise `vcvars64.bat`), CMake 3.31.6, Ninja; Release build, `-DDG_CXX_STANDARD=20`; fresh build dir `C:\dgps4-a9\work\agent9\build` (baseline full host build 556/556 targets).

Commands and observed results:

1. Configure + build new target:
   `cmd /c 'call "...\vcvars64.bat" >nul && cmake -S C:\dgps4-a9\repo -B C:\dgps4-a9\work\agent9\build -G Ninja -DCMAKE_BUILD_TYPE=Release -DDG_CXX_STANDARD=20 && cmake --build C:\dgps4-a9\work\agent9\build --target dg_ps4_runtime_real_flow_tests'`
   → configured OK; compiled `test_runtime_real_flow.cpp.obj` and linked `bin\dg_ps4_runtime_real_flow_tests.exe` (first build had one C4127 on a constant `CHECK`; replaced with `static_assert`, rebuilt clean with no warnings).
2. Direct run: `C:\dgps4-a9\work\agent9\build\bin\dg_ps4_runtime_real_flow_tests.exe`
   → `[test] real_host_runtime_flow_with_telemetry`
   → `[real-flow] boot=Title boot_writes=2 flow_final=gameplay score=30 pause_opens=1 settings_opens=1 round_hash=ae59211c19d6af4e search_result=2 save_loads=1 telemetry_coverage=9/9`
   → `dg_ps4_runtime_real_flow_tests: all checks passed` (exit 0).
3. Focused CTest: `ctest --test-dir C:\dgps4-a9\work\agent9\build -R "dg_ps4|dg_replay_runtime_input|dg_runtime_app" --output-on-failure`
   → 11/11 Passed (incl. `#157 dg_ps4_runtime_real_flow_tests ... Passed 0.74 sec`, existing `dg_ps4_state_telemetry_tests`, `dg_ps4_app_tests`, `dg_runtime_app_tests` 8.12 sec).
4. Full host CTest: `ctest --test-dir C:\dgps4-a9\work\agent9\build --output-on-failure`
   → `100% tests passed, 0 tests failed out of 163` (`Total Test time (real) = 70.06 sec`; includes new test `#157 dg_ps4_runtime_real_flow_tests ... Passed 0.73 sec`; baseline on `20ad5406` was 162/162, +1 new test).
5. Strict source audit on working tree: `python C:\dgps4-a9\work\agent9\entry_audit.py source --repo-root C:\dgps4-a9\repo --out C:\dgps4-a9\work\agent9\audit_source_agent9.json`
   → `[FAIL] source: 2/10 checks passed`; `PASS host_flow_tests -- real_test_sources=test_runtime_real_flow.cpp registered=test_runtime_real_flow.cpp`; `PASS no_placeholder_markers -- hits=0`; remaining 8 failures are the owner entry/doc gaps listed in Findings (expected on `20ad5406` + helper test only).
6. `git -C repo status --short` before commit: only `M tests/ps4_app/CMakeLists.txt` and `?? tests/ps4_app/test_runtime_real_flow.cpp` (+ this report).

## Handoff / Next steps

- Owner agent-13 / agent-48: integrate `tests/ps4_app/test_runtime_real_flow.cpp` + the additive `tests/ps4_app/CMakeLists.txt` block (conflict-free append; may need manual merge with agent-48's `test_runtime_engine.cpp` CMake block on the same file). Once `RuntimeEngine` header lands, consider adding one assertion that the PS4 entry's engine drives these same real modules/states; the host modules and expected values are pinned in this test (`boot=Title`, `boot_writes=2`, `score=30`, `pause_opens=1`, `settings_opens=1`, `round_hash=ae59211c19d6af4e`, `search_result=Lose(2)`, `save_loads=1`, telemetry `9/9`).
- Re-run agent-16 strict audit (`entry_audit.py source/elf/state/verify`) and host ctest on the owner's final `agent-13/p28` sha; at `20ad5406` the audit still fails 8/10 because the entry is the s12 `RuntimeFacade` shell and `docs/ps4/runtime_entry_v2.md` is absent.
- Console/GNM-ON hardware verification of the final entry remains PENDING (agent-16/agent-6 own GNM-ON builds; agent-9 did not run a PS4 toolchain build in this host-test slice).
