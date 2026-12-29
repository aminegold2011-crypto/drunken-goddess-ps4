cmake_minimum_required(VERSION 3.16)
project(dg_avsync_tests LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

enable_testing()

# Standalone dependency setup: disable dependency-owned test suites.
set(DG_PLATFORM_BUILD_TESTS OFF CACHE BOOL "" FORCE)
set(DG_AUDIO_BUILD_TESTS OFF CACHE BOOL "" FORCE)

add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../../src/platform
                 ${CMAKE_CURRENT_BINARY_DIR}/dg_platform)
add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../../src/audio
                 ${CMAKE_CURRENT_BINARY_DIR}/dg_audio)
add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../../src/video
                 ${CMAKE_CURRENT_BINARY_DIR}/dg_video)
add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../../src/render
                 ${CMAKE_CURRENT_BINARY_DIR}/dg_render)

# Minimal d08 fixed-step loop sources (the root build gets these from
# dg_core_state; standalone tests compile only the three loop translation
# units so placeholder states/logging are not dragged in).
add_library(dg_core_loop STATIC
  ${CMAKE_CURRENT_SOURCE_DIR}/../../src/core/event_queue.cpp
  ${CMAKE_CURRENT_SOURCE_DIR}/../../src/core/state_machine.cpp
  ${CMAKE_CURRENT_SOURCE_DIR}/../../src/core/game_loop.cpp
)
target_include_directories(dg_core_loop PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/../../src")
target_compile_features(dg_core_loop PUBLIC cxx_std_17)
set_target_properties(dg_core_loop PROPERTIES CXX_EXTENSIONS OFF)

add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../../src/avsync
                 ${CMAKE_CURRENT_BINARY_DIR}/dg_avsync)

add_executable(dg_avsync_tests
  avsync_tests.cpp
  clock_tests.cpp
  scheduler_tests.cpp
  timeline_tests.cpp
  integration_tests.cpp
  r01_scenario_tests.cpp
)
target_link_libraries(dg_avsync_tests PRIVATE
  dg_avsync dg_video dg_render dg::audio dg::platform dg_core_loop)
if (MSVC)
  target_compile_options(dg_avsync_tests PRIVATE /W4 /permissive-)
else()
  target_compile_options(dg_avsync_tests PRIVATE -Wall -Wextra -Wpedantic)
endif()

add_test(NAME dg_avsync_tests
  COMMAND dg_avsync_tests
          --timing-report ${CMAKE_CURRENT_BINARY_DIR}/avsync_timing_report.txt)
