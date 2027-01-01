# p20 helper (agent-31): cross-module edge-flow regression tests.
#
# New-files-only addition intended to be wired from tests/CMakeLists.txt (or the
# root CMakeLists.txt) with a single `add_subdirectory(p20_edge_flows)` once
# the owner integrates it. The target only depends on already-defined runtime
# library targets and never touches src/playthrough/**.
cmake_minimum_required(VERSION 3.16)

if(NOT TARGET dg_boot_harness OR NOT TARGET dg_search_runtime OR
   NOT TARGET dg_settings_ui OR NOT TARGET dg_persistence OR
   NOT TARGET dg_loc_ui OR NOT TARGET dg_save OR NOT TARGET dg_audio OR
   NOT TARGET dg_gameplay_data OR NOT TARGET dg_search_collection OR
   NOT TARGET dg_boot_sequence OR NOT TARGET dg_core_state OR NOT TARGET dg_ui)
  message(STATUS "p20_edge_flows: runtime targets not available; skipping target")
  return()
endif()

add_executable(dg_p20_edge_flows_tests
  test_p20_edge_flows.cpp
  ${CMAKE_CURRENT_SOURCE_DIR}/../test_framework.cpp
  ${CMAKE_CURRENT_SOURCE_DIR}/../test_main.cpp
)

target_include_directories(dg_p20_edge_flows_tests PRIVATE
  ${CMAKE_CURRENT_SOURCE_DIR}/..
  ${CMAKE_CURRENT_SOURCE_DIR}/../..
  ${CMAKE_CURRENT_SOURCE_DIR}/../../src
  ${CMAKE_CURRENT_SOURCE_DIR}/../../src/persistence/include
  ${CMAKE_CURRENT_SOURCE_DIR}/../../src/save/include
  ${CMAKE_CURRENT_SOURCE_DIR}/../../src/settings_ui/include
  ${CMAKE_CURRENT_SOURCE_DIR}/../../src/audio/include
  ${CMAKE_CURRENT_SOURCE_DIR}/../../src/platform
  ${CMAKE_CURRENT_SOURCE_DIR}/../../src/loc_ui/../..
  ${CMAKE_CURRENT_SOURCE_DIR}/../../src/text/..
  ${CMAKE_CURRENT_SOURCE_DIR}/../../src/input/..
  ${CMAKE_CURRENT_SOURCE_DIR}/../../src/assets/..
  ${CMAKE_CURRENT_SOURCE_DIR}/../../src/video
)

# Repository root is derived from this file's location so the target works
# both from the root project and from an out-of-tree wrapper build.
get_filename_component(_dg_p20_edge_repo_root
  "${CMAKE_CURRENT_SOURCE_DIR}/../.." ABSOLUTE)
target_compile_definitions(dg_p20_edge_flows_tests PRIVATE
  DG_P20_EDGE_REPO_ROOT="${_dg_p20_edge_repo_root}"
)

target_link_libraries(dg_p20_edge_flows_tests PRIVATE
  dg_boot_harness
  dg_boot_slice
  dg_loc_ui_boot
  dg_settings_ui
  dg_loc_ui
  dg_persistence
  dg_boot_sequence
  dg_input
  dg_ui
  dg_platform
  dg_search_runtime
  dg_search_collection
  dg_gameplay_data
  dg_audio
  dg_text
  dg_save
  dg_core_state
  dg_render
  dg_video
  dgpack
  dg_warnings
)

if(CMAKE_SYSTEM_NAME STREQUAL "Windows")
  target_link_libraries(dg_p20_edge_flows_tests PRIVATE winmm user32)
endif()

if(NOT DG_TARGET_PS4)
  add_test(NAME dg_p20_edge_flows_tests COMMAND dg_p20_edge_flows_tests)
endif()
