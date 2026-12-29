cmake_minimum_required(VERSION 3.16)

# Standalone builds create the library/CLI here; the root build already defines
# dg_replay and dg_replay_cli through add_subdirectory(src/replay).
if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(dg_replay_tests LANGUAGES CXX)

  set(CMAKE_CXX_STANDARD 17)
  set(CMAKE_CXX_STANDARD_REQUIRED ON)
  set(CMAKE_CXX_EXTENSIONS OFF)

  enable_testing()

  add_subdirectory(../../src/replay dg_replay_build)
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
