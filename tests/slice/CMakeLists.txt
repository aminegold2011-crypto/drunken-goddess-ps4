cmake_minimum_required(VERSION 3.16)

# Standalone builds assemble the runtime libraries the slice links; the root
# build already defines them through the top-level CMakeLists.txt.
if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(dg_slice_tests LANGUAGES CXX)
  set(CMAKE_CXX_STANDARD 17)
  set(CMAKE_CXX_STANDARD_REQUIRED ON)
  set(CMAKE_CXX_EXTENSIONS OFF)
  enable_testing()

  # Dependency-owned test suites stay off in this standalone build.
  set(DG_PLATFORM_BUILD_TESTS OFF CACHE BOOL "" FORCE)
  set(DGPACK_BUILD_TESTS OFF CACHE BOOL "" FORCE)
  set(DG_AUDIO_BUILD_TESTS OFF CACHE BOOL "" FORCE)
  set(DG_SAVE_BUILD_TESTS OFF CACHE BOOL "" FORCE)
  set(DG_UI_BUILD_TESTS OFF CACHE BOOL "" FORCE)

  add_library(dg_warnings INTERFACE)

  add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../../src/platform
                   ${CMAKE_CURRENT_BINARY_DIR}/dg_platform)
  add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../../src/assets
                   ${CMAKE_CURRENT_BINARY_DIR}/dg_assets)
  add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../../src/audio
                   ${CMAKE_CURRENT_BINARY_DIR}/dg_audio)
  add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../../src/input
                   ${CMAKE_CURRENT_BINARY_DIR}/dg_input)
  add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../../src/save
                   ${CMAKE_CURRENT_BINARY_DIR}/dg_save)
  add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../../src/video
                   ${CMAKE_CURRENT_BINARY_DIR}/dg_video)
  add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../../src/render
                   ${CMAKE_CURRENT_BINARY_DIR}/dg_render)

  add_library(dg_core_state STATIC
    ${CMAKE_CURRENT_SOURCE_DIR}/../../src/core/event_queue.cpp
    ${CMAKE_CURRENT_SOURCE_DIR}/../../src/core/state_machine.cpp
    ${CMAKE_CURRENT_SOURCE_DIR}/../../src/core/game_loop.cpp
    ${CMAKE_CURRENT_SOURCE_DIR}/../../src/core/placeholder_states.cpp
    ${CMAKE_CURRENT_SOURCE_DIR}/../../src/core/headless_host.cpp
  )
  target_include_directories(dg_core_state PUBLIC
    "${CMAKE_CURRENT_SOURCE_DIR}/../../src")
  target_compile_features(dg_core_state PUBLIC cxx_std_17)
  set_target_properties(dg_core_state PROPERTIES CXX_EXTENSIONS OFF)

  add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../../src/slice
                   ${CMAKE_CURRENT_BINARY_DIR}/dg_slice)
endif()

get_filename_component(DG_SLICE_PACK "${CMAKE_CURRENT_SOURCE_DIR}/../fixtures/dgpack/sample.dgpack" ABSOLUTE)
set(DG_SLICE_GOLDEN "${CMAKE_CURRENT_SOURCE_DIR}/golden/vertical_slice_hashes.txt")

add_executable(dg_vertical_slice_tests vertical_slice_tests.cpp)
target_link_libraries(dg_vertical_slice_tests PRIVATE dg_slice dg_warnings)
target_compile_features(dg_vertical_slice_tests PRIVATE cxx_std_17)
set_target_properties(dg_vertical_slice_tests PROPERTIES CXX_EXTENSIONS OFF)

if(NOT DG_TARGET_PS4)
  add_test(
    NAME dg_vertical_slice_tests
    COMMAND dg_vertical_slice_tests
            "${DG_SLICE_PACK}"
            "${DG_SLICE_GOLDEN}"
            "${CMAKE_CURRENT_BINARY_DIR}/e2e_output"
  )

  add_test(
    NAME vertical_slice_cli_golden
    COMMAND dg_vertical_slice
            --pack "${DG_SLICE_PACK}"
            --output-dir "${CMAKE_CURRENT_BINARY_DIR}/cli_output"
            --fresh
            --golden "${DG_SLICE_GOLDEN}"
  )
  set_tests_properties(vertical_slice_cli_golden PROPERTIES
    PASS_REGULAR_EXPRESSION "golden_verified=[0-9]+ keys"
  )

  add_test(
    NAME vertical_slice_cli_null_backend
    COMMAND dg_vertical_slice
            --pack "${DG_SLICE_PACK}"
            --output-dir "${CMAKE_CURRENT_BINARY_DIR}/cli_null_output"
            --fresh
            --backend null
  )
  set_tests_properties(vertical_slice_cli_null_backend PROPERTIES
    PASS_REGULAR_EXPRESSION "backend=null"
  )

  add_test(
    NAME vertical_slice_cli_null_audio
    COMMAND dg_vertical_slice
            --pack "${DG_SLICE_PACK}"
            --output-dir "${CMAKE_CURRENT_BINARY_DIR}/cli_null_audio_output"
            --fresh
            --audio-sink null
  )
  set_tests_properties(vertical_slice_cli_null_audio PROPERTIES
    PASS_REGULAR_EXPRESSION "wav_frames=0"
  )
endif()
