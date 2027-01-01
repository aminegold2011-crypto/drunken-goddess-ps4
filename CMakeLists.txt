cmake_minimum_required(VERSION 3.20)

project(drunken_goddess
  VERSION 0.1.0
  DESCRIPTION "Clean-room PS4 port of Drunken Goddess Reflux"
  LANGUAGES CXX)

# ---------------------------------------------------------------------------
# Options
# ---------------------------------------------------------------------------
set(DG_CXX_STANDARD "20" CACHE STRING "C++ standard used to build the runtime (17 or 20)")
set_property(CACHE DG_CXX_STANDARD PROPERTY STRINGS 17 20)
if(NOT DG_CXX_STANDARD MATCHES "^(17|20)$")
  message(FATAL_ERROR "DG_CXX_STANDARD must be 17 or 20 (got '${DG_CXX_STANDARD}')")
endif()

if(CMAKE_SYSTEM_NAME STREQUAL "Orbis" OR DG_TARGET_PS4)
  set(DG_TARGET_PS4 ON)
else()
  set(DG_TARGET_PS4 OFF)
endif()

if(DG_TARGET_PS4)
  set(_dg_tests_default OFF)
  # Export the target selector to every target (not only dg_core consumers) so
  # host-only memory/synthetic fixtures are compiled out of the PS4 build.
  add_compile_definitions(DG_TARGET_PS4=1)
else()
  set(_dg_tests_default ON)
endif()
option(DG_BUILD_TESTS "Build host CTest unit tests" ${_dg_tests_default})
option(DG_WARNINGS_AS_ERRORS "Treat compiler warnings as errors" OFF)

set(CMAKE_CXX_STANDARD ${DG_CXX_STANDARD})
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

# Single-config generators need a build type; multi-config generators
# (Visual Studio, Xcode, Ninja Multi-Config) ignore it. Reference the cache
# variable explicitly so passing -DCMAKE_BUILD_TYPE never triggers CMake's
# unused-variable warning on multi-config generators.
if(NOT CMAKE_CONFIGURATION_TYPES AND NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE "Release" CACHE STRING "Build type for single-config generators")
endif()
if(NOT CMAKE_CONFIGURATION_TYPES)
  set_property(CACHE CMAKE_BUILD_TYPE PROPERTY STRINGS Debug Release RelWithDebInfo MinSizeRel)
endif()

set(CMAKE_RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/bin")
set(CMAKE_LIBRARY_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/lib")
set(CMAKE_ARCHIVE_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/lib")

# ---------------------------------------------------------------------------
# Shared warning flags
# ---------------------------------------------------------------------------
add_library(dg_warnings INTERFACE)
target_compile_options(dg_warnings INTERFACE
  "$<$<CXX_COMPILER_FRONTEND_VARIANT:MSVC>:/W4>"
  "$<$<CXX_COMPILER_FRONTEND_VARIANT:MSVC>:/permissive->"
  "$<$<CXX_COMPILER_FRONTEND_VARIANT:MSVC>:/utf-8>"
  "$<$<CXX_COMPILER_FRONTEND_VARIANT:MSVC>:/Zc:__cplusplus>"
  "$<$<NOT:$<CXX_COMPILER_FRONTEND_VARIANT:MSVC>>:-Wall>"
  "$<$<NOT:$<CXX_COMPILER_FRONTEND_VARIANT:MSVC>>:-Wextra>"
  "$<$<NOT:$<CXX_COMPILER_FRONTEND_VARIANT:MSVC>>:-Wpedantic>"
)
if(DG_WARNINGS_AS_ERRORS)
  target_compile_options(dg_warnings INTERFACE
    "$<$<CXX_COMPILER_FRONTEND_VARIANT:MSVC>:/WX>"
    "$<$<NOT:$<CXX_COMPILER_FRONTEND_VARIANT:MSVC>>:-Werror>"
  )
endif()

if(DG_BUILD_TESTS)
  enable_testing()
endif()

# Every subproject's host test targets follow the root DG_BUILD_TESTS switch
# so tests are wired exactly once and never leak into PS4/no-test builds.
foreach(_dg_test_option
    DG_PLATFORM_BUILD_TESTS
    DGPACK_BUILD_TESTS
    DG_AUDIO_BUILD_TESTS
    DG_SAVE_BUILD_TESTS
    DG_UI_BUILD_TESTS)
  set(${_dg_test_option} ${DG_BUILD_TESTS} CACHE BOOL "" FORCE)
endforeach()
unset(_dg_test_option)

add_subdirectory(src/platform)
add_subdirectory(src/assets)
# d10 localization/text runtime (dependency-free C++17).
add_subdirectory(src/text)
add_subdirectory(src/audio)
add_subdirectory(src/input)
add_subdirectory(src/save)
add_subdirectory(src/video)

add_subdirectory(src)
add_subdirectory(src/render)
# d10 text runtime is added once above (before audio/input/save/video).
add_subdirectory(src/avsync)
# s15 standalone PS4 device validation probe (links platform/audio/input/video).
add_subdirectory(src/probe)
# r07 deterministic input replay + trace harness; needs core_state and input.
add_subdirectory(src/replay)
# r03 gameplay data loader + pure deterministic rules; g04 Fam sequence runtime.
add_subdirectory(src/gameplay)
# r14 EventScript runtime integration: condition providers, event router, VM adapter.
add_subdirectory(src/event_runtime)
# d05 2D UI text/glyph atlas; must come after src/render so dg_ui can link dg_render.
add_subdirectory(src/ui)
# r22 localization (<->) font atlas runtime integration; needs dg_text, dg_ui and dg_boot_sequence.
add_subdirectory(src/loc_ui)
# r17 scoring/difficulty/result-screen adapter; needs g02 dg_scoring and dg_ui.
add_subdirectory(src/scoring_ui)
add_subdirectory(src/slice)
# r28 runtime persistence service over dg_save/dg_platform/dg_boot_sequence.
add_subdirectory(src/persistence)
# r23 settings/pause menu bindings over dg_ui + dg_persistence + dg_audio + dg_loc_ui.
add_subdirectory(src/settings_ui)
# r12 real-data boot-to-title runtime slice over converted datasets.
add_subdirectory(src/bootslice)
# p75 host boot/title/menu state-flow harness over the r12 slice data and r23 controllers.
add_subdirectory(src/boot_harness)
# s12 PS4 runtime entry facade (host-testable) + concrete PS4 runtime ports.
add_subdirectory(src/ps4_app)
# p81 performance telemetry harness (frame stages, draw counters, memory/load
# accounting, host workload driver). Links dg_core/dg_platform only so the PS4
# build path compiles it unchanged; added before src/runtime so the runtime app
# shell can link dg_perf for `dg_runtime --perf`.
add_subdirectory(src/perf)
# r21/r25 runtime video service + A/V scheduler library (dg_video_runtime) and
# the r11 unified host runtime app shell (dg_runtime_app / dg_runtime). Added
# after gameplay/ui/loc_ui/persistence/settings_ui so the app shell can link
# every merged runtime module.
add_subdirectory(src/runtime)
# p74 host real audio/video playback path (FFmpeg CLI MP4 source + AudioService
# cue mix + deterministic pump/CLI). Host-only; PS4 builds reuse the underlying
# VideoSource/VideoFrameUploader/AudioService/AvRuntime interfaces.
add_subdirectory(src/host_av)
# p20 host full-playthrough composition (boot -> title -> menu -> bar_round ->
# search -> result -> save -> load) emitting one dg-parity-trace-v1 trace.
# Host-only: it drives the deterministic MainGameSession full-round fixture
# (Memory* adapters are compiled out of PS4 builds).
if(NOT DG_TARGET_PS4)
  add_subdirectory(src/playthrough)
endif()

# r19 Fam animation integration (catalog joins + render bridge + deterministic
# headless host) over g04, x08, x09, x10 and x05 metadata. Defined here (after
# src/runtime) because it links dg_fam_runtime and the dg_video_runtime library;
# src/runtime is added late so the r11 app shell can link every runtime module.
if(TARGET dg_fam_runtime AND TARGET dg_video_runtime)
  add_library(dg_fam_integration STATIC
    src/gameplay/fam_asset_catalog.cpp
    src/gameplay/fam_render_bridge.cpp
    src/gameplay/fam_runtime_host.cpp
  )
  add_library(dg::gameplay::fam_integration ALIAS dg_fam_integration)

  target_include_directories(dg_fam_integration PUBLIC "${CMAKE_SOURCE_DIR}/src")
  target_compile_features(dg_fam_integration PUBLIC cxx_std_17)
  set_target_properties(dg_fam_integration PROPERTIES CXX_EXTENSIONS OFF)

  target_link_libraries(dg_fam_integration
    PUBLIC
      dg_fam_runtime
      dg_video_runtime
      dg_video
      dg_render
      dg_avsync
      dg_text
    PRIVATE
      dg_warnings
  )
else()
  message(STATUS "dg_fam_integration skipped: dg_fam_runtime/dg_video_runtime not defined")
endif()

if(DG_BUILD_TESTS)
  add_subdirectory(tests)
  add_subdirectory(tests/input)
  add_subdirectory(tests/render)
  add_subdirectory(tests/video)
  add_subdirectory(tests/runtime)
  add_subdirectory(tests/slice)
  add_subdirectory(tests/gameplay)
  add_subdirectory(tests/scoring_ui)
  add_subdirectory(tests/event_runtime)
  add_subdirectory(tests/text)
  add_subdirectory(tests/loc_ui)
  add_subdirectory(tests/replay)
  add_subdirectory(tests/avsync)
  # p74 host real A/V playback tests (synthetic + real converted assets when
  # the host_av cache is staged).
  if(NOT DG_TARGET_PS4)
    add_subdirectory(tests/host_av)
  endif()
  # s15 standalone PS4 device validation probe host tests.
  add_subdirectory(tests/probe)
  add_subdirectory(tests/persistence)
  # r23 settings/pause menu controller + screen definition tests.
  add_subdirectory(tests/settings_ui)
  add_subdirectory(tests/bootslice)
  # p75 host boot/title/menu state-flow harness tests (host only).
  add_subdirectory(tests/boot_harness)
  # s12 PS4 runtime entry facade state-machine tests (host only).
  add_subdirectory(tests/ps4_app)
  # r11 unified runtime app shell host tests + CLI e2e.
  add_subdirectory(tests/runtime_app)
  # p81 performance harness library tests (injectable clock, deterministic).
  add_subdirectory(tests/perf)
  # p20 host full-playthrough composition tests.
  add_subdirectory(tests/playthrough)
  # p20 helper agent-31 cross-module edge-flow regression tests.
  add_subdirectory(tests/p20_edge_flows)
endif()

# ---------------------------------------------------------------------------
# Wave2/wave3 runtime module inventory
# ---------------------------------------------------------------------------
# Fail at configure time if a runtime library or host test target disappears
# from the root build (for example through a missing add_subdirectory call).
set(_dg_required_targets
  dg_warnings
  dg_platform
  dgpack
  dg_text
  dg_audio
  dg_audio_service
  dg_input
  dg_save
  dg_video
  dg_core
  dg_core_state
  dg_boot_sequence
  dg_bar_rules
  dg_bar_runtime
  dg_story
  dg_render
  dg_avsync
  dg_replay
  dg_video_runtime
  dg_gameplay_data
  dg_gameplay_rules
  dg_scoring
  dg_search_runtime
  dg_gameplay_session
  dg_fam_runtime
  dg_fam_integration
  dg_event_runtime
  dg_ui
  dg_scoring_ui
  dg_settings_ui
  dg_slice
  dg_boot_slice
  dg_boot_slice_cli
  dg_boot_harness
  dg_boot_harness_cli
  dg_ps4_app
  drunken_goddess
  dg_headless_loop
  dg_telemetry_demo
  dg_vertical_slice
  dg_ps4_probe
  dg_perf
)
if(NOT DG_TARGET_PS4)
  list(APPEND _dg_required_targets
    dg_replay_cli
    dg_regression_runner
    dg_story_bundle_cli
    dg_runtime_app
    dg_runtime
    dg_host_av
    dg_host_av_cli
    dg_perf_harness
  )
else()
  list(APPEND _dg_required_targets
    dg_perf_ps4_sample
  )
endif()
if(DG_BUILD_TESTS)
  list(APPEND _dg_required_targets
    dg_tests
    dg_core_state_tests
    dg_boot_sequence_tests
    dg_story_tests
    dg_bar_rules_tests
    dg_bar_runtime_tests
    dg_fam_runtime_tests
    dg_fam_integration_tests
    dg_settings_ui_tests
    dg_platform_testplugin
    dg_test_platform
    dgpack_tests
    dgpack_probe
    dg_audio_tests
    dg_ps4_audio_out_tests
    dg_ps4_audio_runtime_tests
    dg_audio_cue_tests
    dg_audio_service_tests
    dg_save_tests
    dg_save_tests_ps4sim
    dg_input_tests
    dg_render_tests
    dg_ps4_gnm_tests
    dg_ps4_video_presenter_tests
    dg_ps4_video_presentation_tests
    dg_video_tests
    dg_video_ps4_tests
    dg_vertical_slice_tests
    dg_gameplay_json_tests
    dg_gameplay_loader_tests
    dg_gameplay_rules_tests
    dg_gameplay_session_tests
    dg_scoring_tests
    dg_scoring_ui_tests
    dg_event_runtime_tests
    dg_search_runtime_tests
    test_text
    dg_replay_tests
    dg_regression_tests
    dg_avsync_tests
    dg_ps4_probe_tests
    dg_ui_tests
    dg_ui_text_demo
    dg_boot_slice_tests
    dg_boot_harness_tests
    dg_ps4_app_tests
    dg_ps4_window_fallback_tests
    dg_runtime_app_tests
    dg_host_av_tests
    dg_perf_tests
  )
endif()
foreach(_dg_required_target IN LISTS _dg_required_targets)
  if(NOT TARGET ${_dg_required_target})
    message(FATAL_ERROR
      "Required runtime/test CMake target is not wired into the root build: ${_dg_required_target}")
  endif()
endforeach()
unset(_dg_required_target)
unset(_dg_required_targets)

message(STATUS "drunken_goddess ${PROJECT_VERSION}: cxx_std=${DG_CXX_STANDARD} target_ps4=${DG_TARGET_PS4} tests=${DG_BUILD_TESTS}")
