cmake_minimum_required(VERSION 3.16)

# Standalone builds create the library/CLI here; the root build already defines
# dg_replay and dg_replay_cli through add_subdirectory(src/replay).
if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(dg_replay_tests LANGUAGES CXX)

  set(CMAKE_CXX_STANDARD 17)
  set(CMAKE_CXX_STANDARD_REQUIRED ON)
  set(CMAKE_CXX_EXTENSIONS OFF)

  enable_testing()

  # Dependency-owned test suites stay off in this standalone build.
  set(DG_PLATFORM_BUILD_TESTS OFF CACHE BOOL "" FORCE)
  set(DG_AUDIO_BUILD_TESTS OFF CACHE BOOL "" FORCE)

  # r24 avsync scenario support: assemble the same platform/audio/video/render
  # stack the root build provides before src/avsync and src/replay.
  add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../../src/platform
                   ${CMAKE_CURRENT_BINARY_DIR}/dg_platform)
  add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../../src/audio
                   ${CMAKE_CURRENT_BINARY_DIR}/dg_audio)
  add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../../src/video
                   ${CMAKE_CURRENT_BINARY_DIR}/dg_video)
  add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../../src/render
                   ${CMAKE_CURRENT_BINARY_DIR}/dg_render)

  add_subdirectory(../../src/replay dg_replay_build)

  add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../../src/avsync
                   ${CMAKE_CURRENT_BINARY_DIR}/dg_avsync)
  if(TARGET dg_avsync)
    target_compile_definitions(dg_replay PRIVATE DG_REPLAY_HAVE_AVSYNC=1)
    target_link_libraries(dg_replay PRIVATE dg_avsync)
  endif()
endif()

add_executable(dg_replay_tests test_replay.cpp)
target_link_libraries(dg_replay_tests PRIVATE dg_replay)
target_include_directories(dg_replay_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}")

if(MSVC)
  target_compile_options(dg_replay_tests PRIVATE /W4 /utf-8)
else()
  target_compile_options(dg_replay_tests PRIVATE -Wall -Wextra -Wpedantic -Werror)
endif()

add_test(NAME dg_replay_tests COMMAND dg_replay_tests)
add_test(NAME dg_replay_cli_e2e
  COMMAND ${CMAKE_COMMAND}
          -DDG_REPLAY_BIN=$<TARGET_FILE:dg_replay_cli>
          -DWORK_DIR=${CMAKE_CURRENT_BINARY_DIR}/cli_work
          -P ${CMAKE_CURRENT_SOURCE_DIR}/cli_test.cmake)

# --- r24 replay/regression harness tests + golden corpus -------------------
set(DG_REPLAY_GOLDEN_DIR "${CMAKE_CURRENT_SOURCE_DIR}/golden")

add_executable(dg_regression_tests test_regression.cpp)
target_link_libraries(dg_regression_tests PRIVATE dg_replay dg_text)
target_compile_definitions(dg_regression_tests PRIVATE
  DG_REPLAY_GOLDEN_DIR="${DG_REPLAY_GOLDEN_DIR}"
  DG_REGRESSION_WORK_DIR="${CMAKE_CURRENT_BINARY_DIR}/regression_test_work")
if(MSVC)
  target_compile_options(dg_regression_tests PRIVATE /W4 /utf-8)
else()
  target_compile_options(dg_regression_tests PRIVATE -Wall -Wextra -Wpedantic -Werror)
endif()

add_test(NAME dg_regression_tests COMMAND dg_regression_tests)
add_test(NAME dg_regression_runner_verify
  COMMAND $<TARGET_FILE:dg_regression_runner>
          verify --manifest "${DG_REPLAY_GOLDEN_DIR}/manifest.json")
add_test(NAME dg_regression_cli_e2e
  COMMAND ${CMAKE_COMMAND}
          -DDG_REGRESSION_BIN=$<TARGET_FILE:dg_regression_runner>
          -DGOLDEN_DIR=${DG_REPLAY_GOLDEN_DIR}
          -DWORK_DIR=${CMAKE_CURRENT_BINARY_DIR}/regression_cli_work
          -P ${CMAKE_CURRENT_SOURCE_DIR}/regression_cli_test.cmake)
