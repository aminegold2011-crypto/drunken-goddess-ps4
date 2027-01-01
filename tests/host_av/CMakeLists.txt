cmake_minimum_required(VERSION 3.16)

# p74 host real audio/video playback tests. Can be built standalone
# (-S tests/host_av) or from the root project
# (add_subdirectory(tests/host_av)).
if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(dg_host_av_tests LANGUAGES CXX)
  set(CMAKE_CXX_STANDARD 17)
  set(CMAKE_CXX_STANDARD_REQUIRED ON)
  set(CMAKE_CXX_EXTENSIONS OFF)
  enable_testing()
  set(DG_PLATFORM_BUILD_TESTS OFF CACHE BOOL "" FORCE)
  set(DG_AUDIO_BUILD_TESTS OFF CACHE BOOL "" FORCE)
  set(DGPACK_BUILD_TESTS OFF CACHE BOOL "" FORCE)
  set(DG_BUILD_TESTS OFF CACHE BOOL "" FORCE)
endif()

if(NOT DG_TARGET_PS4)
  if(NOT TARGET dg_platform)
    add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../../src/platform
                     ${CMAKE_CURRENT_BINARY_DIR}/dg_platform)
  endif()
  if(NOT TARGET dgpack)
    add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../../src/assets
                     ${CMAKE_CURRENT_BINARY_DIR}/dgpack)
  endif()
  if(NOT TARGET dg_text)
    add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../../src/text
                     ${CMAKE_CURRENT_BINARY_DIR}/dg_text)
  endif()
  if(NOT TARGET dg_audio)
    add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../../src/audio
                     ${CMAKE_CURRENT_BINARY_DIR}/dg_audio)
  endif()
  if(NOT TARGET dg_video)
    add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../../src/video
                     ${CMAKE_CURRENT_BINARY_DIR}/dg_video)
  endif()
  if(NOT TARGET dg_render)
    add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../../src/render
                     ${CMAKE_CURRENT_BINARY_DIR}/dg_render)
  endif()
  if(TARGET dg_core_state)
    set(_dg_host_av_core_target dg_core_state)
  elseif(TARGET dg_core_loop)
    set(_dg_host_av_core_target dg_core_loop)
  else()
    add_library(dg_core_loop STATIC
      ${CMAKE_CURRENT_SOURCE_DIR}/../../src/core/event_queue.cpp
      ${CMAKE_CURRENT_SOURCE_DIR}/../../src/core/state_machine.cpp
      ${CMAKE_CURRENT_SOURCE_DIR}/../../src/core/game_loop.cpp
    )
    target_include_directories(dg_core_loop PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/../../src")
    target_compile_features(dg_core_loop PUBLIC cxx_std_17)
    set_target_properties(dg_core_loop PROPERTIES CXX_EXTENSIONS OFF)
    set(_dg_host_av_core_target dg_core_loop)
  endif()
  if(NOT TARGET dg_avsync)
    add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../../src/avsync
                     ${CMAKE_CURRENT_BINARY_DIR}/dg_avsync)
  endif()
  if(NOT TARGET dg_video_runtime)
    add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../../src/runtime
                     ${CMAKE_CURRENT_BINARY_DIR}/dg_video_runtime)
  endif()
  if(NOT TARGET dg_host_av)
    add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../../src/host_av
                     ${CMAKE_CURRENT_BINARY_DIR}/dg_host_av)
  endif()

  get_filename_component(DG_HOST_AV_REPO_ROOT
                         "${CMAKE_CURRENT_SOURCE_DIR}/../.." ABSOLUTE)

  add_executable(dg_host_av_tests host_av_tests.cpp)
  target_link_libraries(dg_host_av_tests PRIVATE
    dg_host_av
    dg_audio_service
    dg_audio
    dg_video_runtime
    dg_avsync
    dg_video
    dg_render
    dg_text
    dgpack
    dg_platform
    ${_dg_host_av_core_target}
  )
  target_compile_features(dg_host_av_tests PRIVATE cxx_std_17)
  set_target_properties(dg_host_av_tests PROPERTIES CXX_EXTENSIONS OFF)
  target_compile_definitions(dg_host_av_tests PRIVATE
    DG_HOST_AV_REPO_ROOT="${DG_HOST_AV_REPO_ROOT}"
  )
  if(MSVC)
    target_compile_options(dg_host_av_tests PRIVATE /W4 /permissive- /utf-8 /Zc:__cplusplus)
  else()
    target_compile_options(dg_host_av_tests PRIVATE -Wall -Wextra -Wpedantic)
  endif()
  if(TARGET dg_warnings)
    target_link_libraries(dg_host_av_tests PRIVATE dg_warnings)
  endif()

  add_test(NAME dg_host_av_tests COMMAND dg_host_av_tests)
endif()
