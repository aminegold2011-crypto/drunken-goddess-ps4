# r17 scoring/difficulty/result-screen integration adapter tests (host only).
cmake_minimum_required(VERSION 3.16)

if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(dg_scoring_ui_tests LANGUAGES CXX)
  set(CMAKE_CXX_STANDARD 17)
  set(CMAKE_CXX_STANDARD_REQUIRED ON)
  set(CMAKE_CXX_EXTENSIONS OFF)
  enable_testing()
  add_library(dg_warnings INTERFACE)
  target_compile_options(dg_warnings INTERFACE
    "$<$<CXX_COMPILER_FRONTEND_VARIANT:MSVC>:/W4>"
    "$<$<NOT:$<CXX_COMPILER_FRONTEND_VARIANT:MSVC>>:-Wall>"
    "$<$<NOT:$<CXX_COMPILER_FRONTEND_VARIANT:MSVC>>:-Wextra>"
    "$<$<NOT:$<CXX_COMPILER_FRONTEND_VARIANT:MSVC>>:-Wpedantic>"
  )
  if(NOT TARGET dg_scoring_ui)
    add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../../src/scoring_ui
                     ${CMAKE_CURRENT_BINARY_DIR}/dg_scoring_ui_build)
  endif()
endif()

add_executable(dg_scoring_ui_tests test_scoring_ui.cpp)
target_include_directories(dg_scoring_ui_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_compile_definitions(dg_scoring_ui_tests PRIVATE
  "DG_SCORING_UI_REPO_ROOT=\"${CMAKE_CURRENT_SOURCE_DIR}/../..\"")
target_link_libraries(dg_scoring_ui_tests PRIVATE dg_scoring_ui dg_warnings)
target_compile_features(dg_scoring_ui_tests PRIVATE cxx_std_17)
set_target_properties(dg_scoring_ui_tests PROPERTIES CXX_EXTENSIONS OFF)

if(NOT DG_TARGET_PS4)
  add_test(NAME gameplay.scoring_ui COMMAND dg_scoring_ui_tests)
endif()

# p16 helper agent-48: vector-driven tests for recovered result composition.
add_executable(dg_scoring_ui_recovered_tests test_p16_agent48_result_composition.cpp)
target_include_directories(dg_scoring_ui_recovered_tests
  PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_compile_definitions(dg_scoring_ui_recovered_tests PRIVATE
  "DG_SCORING_UI_REPO_ROOT=\"${CMAKE_CURRENT_SOURCE_DIR}/../..\"")
target_link_libraries(dg_scoring_ui_recovered_tests
  PRIVATE dg_scoring_ui dg_gameplay_data dg_warnings)
target_compile_features(dg_scoring_ui_recovered_tests PRIVATE cxx_std_17)
set_target_properties(dg_scoring_ui_recovered_tests PROPERTIES CXX_EXTENSIONS OFF)

if(NOT DG_TARGET_PS4)
  add_test(NAME gameplay.scoring_ui_recovered COMMAND dg_scoring_ui_recovered_tests)
endif()

# p16 helper agent-7: independent cross-check of recovered result composition
# against agent-4's 145-vector oracle (analysis/gameplay/p16_agent4_result_ui_vectors.json).
add_executable(dg_scoring_ui_p16_agent7_crosscheck test_p16_agent7_result_ui_crosscheck.cpp)
target_include_directories(dg_scoring_ui_p16_agent7_crosscheck
  PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_compile_definitions(dg_scoring_ui_p16_agent7_crosscheck PRIVATE
  "DG_SCORING_UI_REPO_ROOT=\"${CMAKE_CURRENT_SOURCE_DIR}/../..\"")
target_link_libraries(dg_scoring_ui_p16_agent7_crosscheck
  PRIVATE dg_scoring_ui dg_gameplay_data dg_warnings)
target_compile_features(dg_scoring_ui_p16_agent7_crosscheck PRIVATE cxx_std_17)
set_target_properties(dg_scoring_ui_p16_agent7_crosscheck PROPERTIES CXX_EXTENSIONS OFF)

# fix12 agent-38: stdin-driven harness exposing the scoring_ui copy of
# GetRetryOpenLevelOptions (0x144e65a70) for differential conformance against
# the Unicorn-emulated original exe (tools/parity/fix12_agent38_retry_cpp_vs_exe.py).
add_executable(dg_fix12_agent38_retry_ui_harness fix12_agent38_retry_ui_harness.cpp)
target_link_libraries(dg_fix12_agent38_retry_ui_harness PRIVATE dg_scoring_ui dg_warnings)
target_compile_features(dg_fix12_agent38_retry_ui_harness PRIVATE cxx_std_17)
set_target_properties(dg_fix12_agent38_retry_ui_harness PROPERTIES CXX_EXTENSIONS OFF)

if(NOT DG_TARGET_PS4)
  add_test(NAME gameplay.scoring_ui_p16_agent7_crosscheck
           COMMAND dg_scoring_ui_p16_agent7_crosscheck)
endif()

# p16 helper agent-29: scoring_ui result-screen conformance tests over the real
# extracted localization tables and differential parity with the recovered
# scoring runtime (gameplay/scoring_recovered).
add_executable(dg_scoring_ui_p16_agent29_tests test_p16_agent29_scoring_ui_conformance.cpp)
target_include_directories(dg_scoring_ui_p16_agent29_tests
  PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_compile_definitions(dg_scoring_ui_p16_agent29_tests PRIVATE
  "DG_SCORING_UI_REPO_ROOT=\"${CMAKE_CURRENT_SOURCE_DIR}/../..\"")
target_link_libraries(dg_scoring_ui_p16_agent29_tests
  PRIVATE dg_scoring_ui dg_gameplay_data dg_warnings)
target_compile_features(dg_scoring_ui_p16_agent29_tests PRIVATE cxx_std_17)
set_target_properties(dg_scoring_ui_p16_agent29_tests PROPERTIES CXX_EXTENSIONS OFF)

if(NOT DG_TARGET_PS4)
  add_test(NAME gameplay.scoring_ui_p16_agent29
           COMMAND dg_scoring_ui_p16_agent29_tests)
endif()
