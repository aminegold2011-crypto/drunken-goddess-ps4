# s12 PS4 runtime entry facade host tests (portable state machine + port
# contract; no PS4 SDK headers are included).
add_executable(dg_ps4_app_tests test_runtime_facade.cpp)
target_link_libraries(dg_ps4_app_tests PRIVATE dg_ps4_app dg_warnings)
target_compile_features(dg_ps4_app_tests PRIVATE cxx_std_17)
set_target_properties(dg_ps4_app_tests PROPERTIES CXX_EXTENSIONS OFF)
if(NOT DG_TARGET_PS4)
  add_test(NAME dg_ps4_app_tests COMMAND dg_ps4_app_tests)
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

# p27: PS4 save-root resolution on host.  Compiles the real platform and
# persistence path modules with DG_PLATFORM_PS4=1 (host fallback, no SDK
# headers) to assert /data/DrunkenGoddessReflux and the DGRS layout.
add_executable(dg_ps4_paths_tests
  test_ps4_paths.cpp
  ../../src/platform/paths.cpp
  ../../src/platform/paths_ps4.cpp
  ../../src/persistence/src/paths.cpp
  ../../src/save/src/paths.cpp
  ../../src/save/src/save_io.cpp
)
target_include_directories(dg_ps4_paths_tests PRIVATE
  "${CMAKE_CURRENT_SOURCE_DIR}/../../src"
  "${CMAKE_CURRENT_SOURCE_DIR}/../../src/save/include"
  "${CMAKE_CURRENT_SOURCE_DIR}/../../src/persistence/include"
)
target_compile_definitions(dg_ps4_paths_tests PRIVATE
  DG_PLATFORM_WINDOWS=0 DG_PLATFORM_LINUX=0 DG_PLATFORM_PS4=1
  DG_PLATFORM_PS4_SDK=0
)
if(WIN32)
  target_compile_definitions(dg_ps4_paths_tests PRIVATE _CRT_SECURE_NO_WARNINGS)
endif()
target_compile_features(dg_ps4_paths_tests PRIVATE cxx_std_17)
if(MSVC)
  target_compile_options(dg_ps4_paths_tests PRIVATE /W4 /utf-8)
else()
  target_compile_options(dg_ps4_paths_tests PRIVATE -Wall -Wextra -Wpedantic -Werror)
endif()
if(NOT DG_TARGET_PS4)
  add_test(NAME dg_ps4_paths_tests COMMAND dg_ps4_paths_tests)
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

# p28 helper (agent-55): independent RuntimeEngine acceptance trace test.
# Drives the public RuntimeEngine API through the full nine-state flow with a
# real dg::core::Telemetry log file bound via RuntimeEngineConfig::telemetry,
# then reads the log back from disk and asserts the STATE / STATE_SUMMARY
# contract validated by tools/ps4/p28/agent55/verify_runtime_engine.py.
# Host-only ctest registration; no PS4 SDK headers.
add_executable(dg_ps4_runtime_engine_trace_tests test_runtime_engine_trace.cpp)
target_link_libraries(dg_ps4_runtime_engine_trace_tests PRIVATE
  dg_ps4_app
  dg_core
  dg_warnings
)
target_compile_features(dg_ps4_runtime_engine_trace_tests PRIVATE cxx_std_17)
set_target_properties(dg_ps4_runtime_engine_trace_tests PROPERTIES CXX_EXTENSIONS OFF)
target_compile_definitions(dg_ps4_runtime_engine_trace_tests PRIVATE
  DG_P28_TRACE_REPO_ROOT="${CMAKE_CURRENT_SOURCE_DIR}/../.."
)
if(MSVC)
  target_compile_options(dg_ps4_runtime_engine_trace_tests PRIVATE /W4 /utf-8)
else()
  target_compile_options(dg_ps4_runtime_engine_trace_tests PRIVATE -Wall -Wextra -Wpedantic -Werror)
endif()
if(NOT DG_TARGET_PS4)
  add_test(NAME dg_ps4_runtime_engine_trace_tests COMMAND dg_ps4_runtime_engine_trace_tests)
endif()

# p28 helper (agent-17): independent RuntimeEngine host integration test.
# Cross-checks the engine against direct recovered module calls (boot slice,
# UI flow, full-round scenario), disk DGRS reload, the lose branch, state
# telemetry emission through config.telemetry and attachTelemetry(), and the
# explicit no-assets overlay failure. Host-only test target (no PS4 SDK).
add_executable(dg_ps4_runtime_engine_host_tests test_runtime_engine_host.cpp)
target_link_libraries(dg_ps4_runtime_engine_host_tests PRIVATE
  dg_ps4_app
  dg_core
  dg_ui
  dg_persistence
  dg_warnings
)
target_compile_features(dg_ps4_runtime_engine_host_tests PRIVATE cxx_std_17)
set_target_properties(dg_ps4_runtime_engine_host_tests PROPERTIES CXX_EXTENSIONS OFF)
target_compile_definitions(dg_ps4_runtime_engine_host_tests PRIVATE
  DG_RUNTIME_ENGINE_HOST_REPO_ROOT="${CMAKE_CURRENT_SOURCE_DIR}/../.."
)
if(MSVC)
  target_compile_options(dg_ps4_runtime_engine_host_tests PRIVATE /W4 /utf-8)
else()
  target_compile_options(dg_ps4_runtime_engine_host_tests PRIVATE -Wall -Wextra -Wpedantic -Werror)
endif()
if(NOT DG_TARGET_PS4)
  add_test(NAME dg_ps4_runtime_engine_host_tests COMMAND dg_ps4_runtime_engine_host_tests)
endif()

# p28 helper (agent-43): story_event real-flow integration test.  Drives the
# real decoded story_bundle.json (9 recovered EventScripts, 344 events, 533
# commands) through ScriptVm + RuntimeAdapter + EventRouter + RuntimeState
# services on top of the owner RuntimeEngine slice and asserts the runtime
# state mutations and event-driven RuntimeStateTelemetry STATE records.
if(NOT DG_TARGET_PS4 AND TARGET dg_event_runtime AND TARGET dg_story)
  add_executable(dg_ps4_runtime_story_flow_tests test_runtime_story_flow.cpp)
  target_link_libraries(dg_ps4_runtime_story_flow_tests PRIVATE
    dg_ps4_app
    dg_event_runtime
    dg_story
    dg_warnings
  )
  target_compile_features(dg_ps4_runtime_story_flow_tests PRIVATE cxx_std_17)
  set_target_properties(dg_ps4_runtime_story_flow_tests PROPERTIES CXX_EXTENSIONS OFF)
  target_compile_definitions(dg_ps4_runtime_story_flow_tests PRIVATE
    DG_RUNTIME_APP_REPO_ROOT="${CMAKE_CURRENT_SOURCE_DIR}/../.."
  )
  if(MSVC)
    target_compile_options(dg_ps4_runtime_story_flow_tests PRIVATE /W4 /utf-8)
  else()
    target_compile_options(dg_ps4_runtime_story_flow_tests PRIVATE -Wall -Wextra -Wpedantic -Werror)
  endif()
  add_test(NAME dg_ps4_runtime_story_flow_tests COMMAND dg_ps4_runtime_story_flow_tests)
endif()
