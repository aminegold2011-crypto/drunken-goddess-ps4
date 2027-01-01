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

# fix05: real decoded-video boot logo backend + single shared VideoService
# wiring (P01-D). Uses a deterministic fake PS4 decode hook for default runs
# and an env-gated real original logo decode through OpenH264 when
# DG_FIX05_LOGO_MP4 / DG_VIDEO_ORIGINAL_DIR (or the local cache) is available.
add_executable(dg_ps4_boot_logo_video_tests test_boot_logo_video.cpp)
target_link_libraries(dg_ps4_boot_logo_video_tests PRIVATE
  dg_ps4_app
  dg_ui
  dg_warnings
)
target_include_directories(dg_ps4_boot_logo_video_tests PRIVATE
  "${CMAKE_CURRENT_SOURCE_DIR}/../runtime"
)
target_compile_features(dg_ps4_boot_logo_video_tests PRIVATE cxx_std_17)
set_target_properties(dg_ps4_boot_logo_video_tests PROPERTIES CXX_EXTENSIONS OFF)
target_compile_definitions(dg_ps4_boot_logo_video_tests PRIVATE
  DG_BOOT_LOGO_TEST_REPO_ROOT="${CMAKE_CURRENT_SOURCE_DIR}/../.."
)
if(MSVC)
  target_compile_options(dg_ps4_boot_logo_video_tests PRIVATE /W4 /utf-8)
else()
  target_compile_options(dg_ps4_boot_logo_video_tests PRIVATE -Wall -Wextra -Wpedantic -Werror)
endif()
if(NOT DG_TARGET_PS4)
  add_test(NAME dg_ps4_boot_logo_video_tests COMMAND dg_ps4_boot_logo_video_tests)
endif()

# fix05 helper review (agent-33): boot-logo presentation ordering through the
# real RuntimeEngine + Ps4VideoPresentation + Ps4VideoPresenter (host software
# renderer, fake decode hook + env-gated real original logo via OpenH264).
add_executable(dg_ps4_boot_logo_present_tests test_boot_logo_presentation_review.cpp)
target_link_libraries(dg_ps4_boot_logo_present_tests PRIVATE
  dg_ps4_app
  dg_ui
  dg_render
  dg_video_runtime
  dg_warnings
)
target_include_directories(dg_ps4_boot_logo_present_tests PRIVATE
  "${CMAKE_CURRENT_SOURCE_DIR}/../runtime"
)
target_compile_features(dg_ps4_boot_logo_present_tests PRIVATE cxx_std_17)
set_target_properties(dg_ps4_boot_logo_present_tests PROPERTIES CXX_EXTENSIONS OFF)
target_compile_definitions(dg_ps4_boot_logo_present_tests PRIVATE
  DG_BOOT_LOGO_TEST_REPO_ROOT="${CMAKE_CURRENT_SOURCE_DIR}/../.."
)
if(MSVC)
  target_compile_options(dg_ps4_boot_logo_present_tests PRIVATE /W4 /utf-8)
else()
  target_compile_options(dg_ps4_boot_logo_present_tests PRIVATE -Wall -Wextra -Wpedantic -Werror)
endif()
if(NOT DG_TARGET_PS4)
  add_test(NAME dg_ps4_boot_logo_present_tests COMMAND dg_ps4_boot_logo_present_tests)
endif()

# fix05 helper agent-39: production movie command routing
# (MoviePresentationService -> single VideoService) + truthful router
# capability filter + recovered comic movie aliases + env-gated real
# original movie decode through recovered EventScript scripts.
add_executable(dg_ps4_movie_command_routing_tests test_movie_command_routing.cpp)
target_link_libraries(dg_ps4_movie_command_routing_tests PRIVATE
  dg_ps4_app
  dg_ui
  dg_warnings
)
target_include_directories(dg_ps4_movie_command_routing_tests PRIVATE
  "${CMAKE_CURRENT_SOURCE_DIR}/../runtime"
)
target_compile_features(dg_ps4_movie_command_routing_tests PRIVATE cxx_std_17)
set_target_properties(dg_ps4_movie_command_routing_tests PROPERTIES CXX_EXTENSIONS OFF)
target_compile_definitions(dg_ps4_movie_command_routing_tests PRIVATE
  DG_MOVIE_ROUTING_TEST_REPO_ROOT="${CMAKE_CURRENT_SOURCE_DIR}/../.."
)
if(MSVC)
  target_compile_options(dg_ps4_movie_command_routing_tests PRIVATE /W4 /utf-8)
else()
  target_compile_options(dg_ps4_movie_command_routing_tests PRIVATE -Wall -Wextra -Wpedantic -Werror)
endif()
if(NOT DG_TARGET_PS4)
  add_test(NAME dg_ps4_movie_command_routing_tests COMMAND dg_ps4_movie_command_routing_tests)
endif()

# fix05 helper review (agent-26): end-to-end A/V boot-logo integration on the
# integrated candidate (RuntimeEngine + single shared VideoService +
# Ps4VideoPresentation/Ps4VideoPresenter + OpenH264 + FDK-AAC movie audio +
# Ps4AudioOutClock driven at 800 frames per 60 Hz tick), plus real movie_00
# (seek/replay) and no-audio movie_51 through the merged service.
add_executable(dg_boot_logo_av_integration_tests test_boot_logo_av_integration.cpp)
target_link_libraries(dg_boot_logo_av_integration_tests PRIVATE
  dg_ps4_app
  dg_ui
  dg_render
  dg_video_runtime
  dg_video
  dg_warnings
)
target_include_directories(dg_boot_logo_av_integration_tests PRIVATE
  "${CMAKE_CURRENT_SOURCE_DIR}/../runtime"
)
target_compile_features(dg_boot_logo_av_integration_tests PRIVATE cxx_std_17)
set_target_properties(dg_boot_logo_av_integration_tests PROPERTIES CXX_EXTENSIONS OFF)
target_compile_definitions(dg_boot_logo_av_integration_tests PRIVATE
  DG_BOOT_LOGO_TEST_REPO_ROOT="${CMAKE_CURRENT_SOURCE_DIR}/../.."
)
if(MSVC)
  target_compile_options(dg_boot_logo_av_integration_tests PRIVATE /W4 /utf-8)
else()
  target_compile_options(dg_boot_logo_av_integration_tests PRIVATE -Wall -Wextra -Wpedantic -Werror)
endif()
if(NOT DG_TARGET_PS4)
  add_test(NAME dg_boot_logo_av_integration_tests COMMAND dg_boot_logo_av_integration_tests)
endif()

# fix05 helper review (agent-48): end-to-end A/V playback parity harness on the
# merged tree (Ps4VideoPresenter + VideoService + MovieAudioPlayback +
# Ps4AudioOutClock + OpenH264 decode hook + RuntimeEngine boot logo path) with
# the real original shipping movies. Env-gated by DG_VIDEO_ORIGINAL_DIR and
# DG_FIX05_AV_PARITY_DIR (FFmpeg goldens from
# tools/video/fix05_agent48_av_parity.py) so default CTest runs skip cleanly
# without originals.
add_executable(dg_fix05_av_parity_tests fix05_av_parity_tests.cpp)
target_link_libraries(dg_fix05_av_parity_tests PRIVATE
  dg_ps4_app
  dg_ui
  dg_render
  dg_video_runtime
  dg_warnings
)
target_include_directories(dg_fix05_av_parity_tests PRIVATE
  "${CMAKE_CURRENT_SOURCE_DIR}/../runtime"
)
target_compile_features(dg_fix05_av_parity_tests PRIVATE cxx_std_17)
set_target_properties(dg_fix05_av_parity_tests PROPERTIES CXX_EXTENSIONS OFF)
target_compile_definitions(dg_fix05_av_parity_tests PRIVATE
  DG_BOOT_LOGO_TEST_REPO_ROOT="${CMAKE_CURRENT_SOURCE_DIR}/../.."
)
if(MSVC)
  target_compile_options(dg_fix05_av_parity_tests PRIVATE /W4 /utf-8)
else()
  target_compile_options(dg_fix05_av_parity_tests PRIVATE -Wall -Wextra -Wpedantic -Werror)
endif()
if(NOT DG_TARGET_PS4)
  add_test(NAME dg_fix05_av_parity_tests COMMAND dg_fix05_av_parity_tests)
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
