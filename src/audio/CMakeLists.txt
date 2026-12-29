cmake_minimum_required(VERSION 3.16)
project(dg_audio LANGUAGES CXX)

option(DG_AUDIO_BUILD_TESTS "Build dg_audio host tests" ON)

add_library(dg_audio STATIC
  src/audio_types.cpp
  src/audio_clip.cpp
  src/audio_stream.cpp
  src/mixer.cpp
  src/wav_io.cpp
  src/wav_backend.cpp
  src/cue_manifest.cpp
  src/cue_controller.cpp
)
add_library(dg::audio ALIAS dg_audio)
target_include_directories(dg_audio PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include>
)
target_compile_features(dg_audio PUBLIC cxx_std_17)
set_target_properties(dg_audio PROPERTIES CXX_EXTENSIONS OFF)

if(MSVC)
  target_compile_options(dg_audio PRIVATE /W4 /permissive-)
else()
  target_compile_options(dg_audio PRIVATE -Wall -Wextra -Wpedantic)
endif()
if(WIN32)
  target_compile_definitions(dg_audio PRIVATE _CRT_SECURE_NO_WARNINGS)
endif()

if(DG_AUDIO_BUILD_TESTS AND (CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR OR DG_BUILD_TESTS))
  if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
    enable_testing()
  endif()
  add_executable(dg_audio_tests tests/test_audio.cpp)
  target_link_libraries(dg_audio_tests PRIVATE dg_audio)
  target_compile_features(dg_audio_tests PRIVATE cxx_std_17)
  set_target_properties(dg_audio_tests PROPERTIES CXX_EXTENSIONS OFF)
  if(MSVC)
    target_compile_options(dg_audio_tests PRIVATE /W4 /permissive-)
  else()
    target_compile_options(dg_audio_tests PRIVATE -Wall -Wextra -Wpedantic)
  endif()
  if(WIN32)
    target_compile_definitions(dg_audio_tests PRIVATE _CRT_SECURE_NO_WARNINGS)
  endif()
  add_test(NAME dg_audio_tests
    COMMAND dg_audio_tests --out-dir "${CMAKE_CURRENT_BINARY_DIR}/test_output")

  # Audio cue controller tests (task g05). The manifest path is baked in for
  # the CMake build; the test also searches relative fallbacks for manual runs.
  add_executable(dg_audio_cue_tests tests/test_cue_controller.cpp)
  target_link_libraries(dg_audio_cue_tests PRIVATE dg_audio)
  target_compile_features(dg_audio_cue_tests PRIVATE cxx_std_17)
  set_target_properties(dg_audio_cue_tests PROPERTIES CXX_EXTENSIONS OFF)
  target_compile_definitions(dg_audio_cue_tests PRIVATE
    DG_AUDIO_CUE_MANIFEST_PATH="${CMAKE_CURRENT_SOURCE_DIR}/../../data/audio/audio_cue_manifest.json"
  )
  if(MSVC)
    target_compile_options(dg_audio_cue_tests PRIVATE /W4 /permissive-)
  else()
    target_compile_options(dg_audio_cue_tests PRIVATE -Wall -Wextra -Wpedantic)
  endif()
  if(WIN32)
    target_compile_definitions(dg_audio_cue_tests PRIVATE _CRT_SECURE_NO_WARNINGS)
  endif()
  add_test(NAME dg_audio_cue_tests
    COMMAND dg_audio_cue_tests --out-dir "${CMAKE_CURRENT_BINARY_DIR}/test_output")
endif()
