# s12 PS4 runtime entry facade host tests (portable state machine + port
# contract; no PS4 SDK headers are included).
add_executable(dg_ps4_app_tests test_runtime_facade.cpp)
target_link_libraries(dg_ps4_app_tests PRIVATE dg_ps4_app dg_warnings)
target_compile_features(dg_ps4_app_tests PRIVATE cxx_std_17)
set_target_properties(dg_ps4_app_tests PROPERTIES CXX_EXTENSIONS OFF)
# p29 device marker contract formatters + real persistence/console-command
# helper tests (host only; no PS4 SDK headers).
add_executable(dg_device_markers_tests test_device_markers.cpp)
target_link_libraries(dg_device_markers_tests PRIVATE dg_ps4_app dg_persistence dg_warnings)
target_compile_features(dg_device_markers_tests PRIVATE cxx_std_17)
set_target_properties(dg_device_markers_tests PROPERTIES CXX_EXTENSIONS OFF)
if(NOT DG_TARGET_PS4)
  add_test(NAME dg_ps4_app_tests COMMAND dg_ps4_app_tests)
  add_test(NAME dg_device_markers_tests COMMAND dg_device_markers_tests)
endif()

# p27: replay-backed RuntimeInput host tests (binary/JSON replay loading,
# per-frame raw input playback, logical consistency checks, corrupt rejection).
add_executable(dg_replay_runtime_input_tests test_replay_runtime_input.cpp)
target_link_libraries(dg_replay_runtime_input_tests PRIVATE dg_ps4_app dg_replay dg_input dg_warnings)
target_compile_features(dg_replay_runtime_input_tests PRIVATE cxx_std_17)
set_target_properties(dg_replay_runtime_input_tests PROPERTIES CXX_EXTENSIONS OFF)
if(MSVC)
  target_compile_options(dg_replay_runtime_input_tests PRIVATE /W4 /utf-8)
else()
  target_compile_options(dg_replay_runtime_input_tests PRIVATE -Wall -Wextra -Wpedantic -Werror)
endif()
if(NOT DG_TARGET_PS4)
  add_test(NAME dg_replay_runtime_input_tests COMMAND dg_replay_runtime_input_tests)
endif()

# p28 real-flow state telemetry observer host tests (deterministic fake clock;
# no PS4 SDK headers are included).
add_executable(dg_ps4_state_telemetry_tests test_runtime_state_telemetry.cpp)
target_link_libraries(dg_ps4_state_telemetry_tests PRIVATE dg_ps4_app dg_core dg_warnings)
target_compile_features(dg_ps4_state_telemetry_tests PRIVATE cxx_std_17)
set_target_properties(dg_ps4_state_telemetry_tests PROPERTIES CXX_EXTENSIONS OFF)
if(NOT DG_TARGET_PS4)
  add_test(NAME dg_ps4_state_telemetry_tests COMMAND dg_ps4_state_telemetry_tests)
endif()

# p28 host real-flow integration test (helper agent-9). Drives the real
# recovered host runtime modules through all 9 RuntimeFlowState states and
# asserts RuntimeStateTelemetry emits STATE/STATE_SUMMARY coverage=9/9.
# Host-only: dg_runtime_app is not built for DG_TARGET_PS4.
if(NOT DG_TARGET_PS4 AND TARGET dg_runtime_app AND TARGET dg_gameplay_session)
  add_executable(dg_ps4_runtime_real_flow_tests test_runtime_real_flow.cpp)
  target_link_libraries(dg_ps4_runtime_real_flow_tests PRIVATE
    dg_ps4_app
    dg_runtime_app
    dg_gameplay_session
    dg_warnings
  )
  target_compile_features(dg_ps4_runtime_real_flow_tests PRIVATE cxx_std_17)
  set_target_properties(dg_ps4_runtime_real_flow_tests PROPERTIES CXX_EXTENSIONS OFF)
  target_compile_definitions(dg_ps4_runtime_real_flow_tests PRIVATE
    DG_RUNTIME_APP_REPO_ROOT="${CMAKE_CURRENT_SOURCE_DIR}/../.."
  )
  if(MSVC)
    target_compile_options(dg_ps4_runtime_real_flow_tests PRIVATE /W4 /utf-8)
  else()
    target_compile_options(dg_ps4_runtime_real_flow_tests PRIVATE -Wall -Wextra -Wpedantic -Werror)
  endif()
  add_test(NAME dg_ps4_runtime_real_flow_tests COMMAND dg_ps4_runtime_real_flow_tests)
endif()

# fix10 helper agent-33: independent original-vs-port BCS save/persistence
# probe (evidence-gathering executable, deliberately NOT registered with
# ctest because it reports MISMATCH rows on an unfixed tree). Drives the real
# dg_save BCS codec and the real RuntimeEngine persistence flow.
add_executable(dg_fix10_agent33_live_save_probe test_fix10_agent33_live_save_probe.cpp)
target_link_libraries(dg_fix10_agent33_live_save_probe PRIVATE
  dg_ps4_app
  dg_save
  dg_warnings
)
target_compile_features(dg_fix10_agent33_live_save_probe PRIVATE cxx_std_17)
set_target_properties(dg_fix10_agent33_live_save_probe PROPERTIES CXX_EXTENSIONS OFF)
if(MSVC)
  target_compile_options(dg_fix10_agent33_live_save_probe PRIVATE /W4 /utf-8)
else()
  target_compile_options(dg_fix10_agent33_live_save_probe PRIVATE -Wall -Wextra -Wpedantic -Werror)
endif()

# p28 RuntimeEngine host test (owner): composes the real recovered modules
# behind RuntimeEngine, drives all nine canonical flow states, checks the
# recovered EventScript/persistence paths and the explicit no-assets overlay
# failure mode. No PS4 SDK headers are included.
add_executable(dg_ps4_runtime_engine_tests test_runtime_engine.cpp)
target_link_libraries(dg_ps4_runtime_engine_tests PRIVATE
  dg_ps4_app
  dg_ui
  dg_warnings
)
target_compile_features(dg_ps4_runtime_engine_tests PRIVATE cxx_std_17)
set_target_properties(dg_ps4_runtime_engine_tests PROPERTIES CXX_EXTENSIONS OFF)
target_compile_definitions(dg_ps4_runtime_engine_tests PRIVATE
  DG_RUNTIME_ENGINE_REPO_ROOT="${CMAKE_CURRENT_SOURCE_DIR}/../.."
)
if(MSVC)
  target_compile_options(dg_ps4_runtime_engine_tests PRIVATE /W4 /utf-8)
else()
  target_compile_options(dg_ps4_runtime_engine_tests PRIVATE -Wall -Wextra -Wpedantic -Werror)
endif()
if(NOT DG_TARGET_PS4)
  add_test(NAME dg_ps4_runtime_engine_tests COMMAND dg_ps4_runtime_engine_tests)
endif()

# p91 host entry-flow test: drives RuntimeEngine through the same per-frame
# recovered sequence as ps4_entry.cpp (boot/title from start(), one transition
# per presented frame, 9/9 states) with the observer bound to a real
# AppTelemetry log file and checks the STATE / STATE_SUMMARY records.
add_executable(dg_ps4_entry_real_flow_tests test_entry_real_flow.cpp)
target_link_libraries(dg_ps4_entry_real_flow_tests PRIVATE
  dg_ps4_app
  dg_core
  dg_warnings
)
target_compile_features(dg_ps4_entry_real_flow_tests PRIVATE cxx_std_17)
set_target_properties(dg_ps4_entry_real_flow_tests PROPERTIES CXX_EXTENSIONS OFF)
target_compile_definitions(dg_ps4_entry_real_flow_tests PRIVATE
  DG_PS4_ENTRY_TEST_REPO_ROOT="${CMAKE_CURRENT_SOURCE_DIR}/../.."
)
if(MSVC)
  target_compile_options(dg_ps4_entry_real_flow_tests PRIVATE /W4 /utf-8)
else()
  target_compile_options(dg_ps4_entry_real_flow_tests PRIVATE -Wall -Wextra -Wpedantic -Werror)
endif()
if(NOT DG_TARGET_PS4)
  add_test(NAME dg_ps4_entry_real_flow_tests COMMAND dg_ps4_entry_real_flow_tests)
endif()

# p91/p92 entry flow router + entry telemetry binding host test: maps fresh
# logical action edges onto the real RuntimeEngine transitions through all
# nine canonical states and writes the real STATE/STATE_SUMMARY log through
# AppTelemetry (optional argv[1] selects the log path for audit evidence).
add_executable(dg_ps4_runtime_entry_flow_tests test_runtime_entry_flow.cpp)
target_link_libraries(dg_ps4_runtime_entry_flow_tests PRIVATE
  dg_ps4_app
  dg_core
  dg_input
  dg_warnings
)
target_compile_features(dg_ps4_runtime_entry_flow_tests PRIVATE cxx_std_17)
set_target_properties(dg_ps4_runtime_entry_flow_tests PROPERTIES CXX_EXTENSIONS OFF)
target_compile_definitions(dg_ps4_runtime_entry_flow_tests PRIVATE
  DG_RUNTIME_ENTRY_REPO_ROOT="${CMAKE_CURRENT_SOURCE_DIR}/../.."
)
if(MSVC)
  target_compile_options(dg_ps4_runtime_entry_flow_tests PRIVATE /W4 /utf-8)
else()
  target_compile_options(dg_ps4_runtime_entry_flow_tests PRIVATE -Wall -Wextra -Wpedantic -Werror)
endif()
if(NOT DG_TARGET_PS4)
  add_test(NAME dg_ps4_runtime_entry_flow_tests COMMAND dg_ps4_runtime_entry_flow_tests)
endif()

# p27: PS4 window backend host compile-check/state-machine test
# (DG_PLATFORM_PS4=1, DG_PLATFORM_PS4_SDK=0 without OpenOrbis headers).
add_executable(dg_ps4_window_fallback_tests
  test_ps4_window_fallback.cpp
  ../../src/platform/window.cpp
  ../../src/platform/window_ps4.cpp
)
target_include_directories(dg_ps4_window_fallback_tests PRIVATE
  "${CMAKE_CURRENT_SOURCE_DIR}/../../src"
)
target_compile_definitions(dg_ps4_window_fallback_tests PRIVATE
  DG_PLATFORM_WINDOWS=0 DG_PLATFORM_LINUX=0 DG_PLATFORM_PS4=1
  DG_PLATFORM_PS4_SDK=0
)
target_compile_features(dg_ps4_window_fallback_tests PRIVATE cxx_std_17)
if(MSVC)
  target_compile_options(dg_ps4_window_fallback_tests PRIVATE /W4 /utf-8)
else()
  target_compile_options(dg_ps4_window_fallback_tests PRIVATE -Wall -Wextra -Wpedantic -Werror)
endif()
if(NOT DG_TARGET_PS4)
  add_test(NAME dg_ps4_window_fallback_tests COMMAND dg_ps4_window_fallback_tests)
endif()

# fix10 helper (agent-43): independent original-vs-port RuntimeEngine BCS
# persistence acceptance harness.  Prints ROW/OBS evidence lines; no add_test
# so the pre-fix baseline stays a green build (use --gate on the fixed tree).
add_executable(dg_fix10_agent43_runtime_bcs test_fix10_agent43_runtime_bcs.cpp)
target_link_libraries(dg_fix10_agent43_runtime_bcs PRIVATE
  dg_ps4_app
  dg_save
  dg_persistence
  dg_ui
  dg_warnings
)
target_compile_features(dg_fix10_agent43_runtime_bcs PRIVATE cxx_std_17)
set_target_properties(dg_fix10_agent43_runtime_bcs PROPERTIES CXX_EXTENSIONS OFF)
target_compile_definitions(dg_fix10_agent43_runtime_bcs PRIVATE
  DG_RUNTIME_ENGINE_REPO_ROOT="${CMAKE_CURRENT_SOURCE_DIR}/../.."
  DG_SAVE_FIXTURE_DIR="${CMAKE_CURRENT_SOURCE_DIR}/../../src/save/tests/fixtures"
)
if(MSVC)
  target_compile_options(dg_fix10_agent43_runtime_bcs PRIVATE /W4 /utf-8)
else()
  target_compile_options(dg_fix10_agent43_runtime_bcs PRIVATE -Wall -Wextra -Wpedantic -Werror)
endif()

# fix10 helper (agent-37): regression tests for the recovered legacy save scan
# (VA 0x1461b0cf0) wired through BcsPersistence (directory named *.sav ignored,
# rollback on copy failure, active-root gate, PS4 nested layout no-op).
add_executable(dg_fix10_agent37_legacy_scan_tests test_fix10_agent37_legacy_scan.cpp)
target_link_libraries(dg_fix10_agent37_legacy_scan_tests PRIVATE
  dg_ps4_app
  dg_save
  dg_warnings
)
target_compile_features(dg_fix10_agent37_legacy_scan_tests PRIVATE cxx_std_17)
set_target_properties(dg_fix10_agent37_legacy_scan_tests PROPERTIES CXX_EXTENSIONS OFF)
target_compile_definitions(dg_fix10_agent37_legacy_scan_tests PRIVATE
  DG_SAVE_FIXTURE_DIR="${CMAKE_CURRENT_SOURCE_DIR}/../../src/save/tests/fixtures"
)
if(MSVC)
  target_compile_options(dg_fix10_agent37_legacy_scan_tests PRIVATE /W4 /utf-8)
else()
  target_compile_options(dg_fix10_agent37_legacy_scan_tests PRIVATE -Wall -Wextra -Wpedantic -Werror)
endif()
if(NOT DG_TARGET_PS4)
  add_test(NAME dg_fix10_agent37_legacy_scan_tests COMMAND dg_fix10_agent37_legacy_scan_tests)
endif()
