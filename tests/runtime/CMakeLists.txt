cmake_minimum_required(VERSION 3.16)

# r21 runtime video service tests: manifest/catalog/path resolution plus
# headless deterministic VideoService lifecycle, fade, audio-clock and renderer
# upload tests. Can be built standalone (-S tests/runtime) or from the root
# project (add_subdirectory(tests/runtime)).
if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(dg_runtime_tests LANGUAGES CXX)
  set(CMAKE_CXX_STANDARD 17)
  set(CMAKE_CXX_STANDARD_REQUIRED ON)
  set(CMAKE_CXX_EXTENSIONS OFF)
  enable_testing()
  # Standalone dependency setup: disable dependency-owned test suites.
  set(DG_PLATFORM_BUILD_TESTS OFF CACHE BOOL "" FORCE)
  set(DG_AUDIO_BUILD_TESTS OFF CACHE BOOL "" FORCE)
endif()

if(NOT TARGET dg_platform)
  add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../../src/platform
                   ${CMAKE_CURRENT_BINARY_DIR}/dg_platform)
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

# Standalone builds need a fixed-step core target for src/avsync. The root
# build already provides dg_core_state; standalone tests compile only the
# three loop translation units (same pattern as tests/avsync).
if(TARGET dg_core_state)
  set(_dg_runtime_core_target dg_core_state)
elseif(TARGET dg_core_loop)
  set(_dg_runtime_core_target dg_core_loop)
else()
  add_library(dg_core_loop STATIC
    ${CMAKE_CURRENT_SOURCE_DIR}/../../src/core/event_queue.cpp
    ${CMAKE_CURRENT_SOURCE_DIR}/../../src/core/state_machine.cpp
    ${CMAKE_CURRENT_SOURCE_DIR}/../../src/core/game_loop.cpp
  )
  target_include_directories(dg_core_loop PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/../../src")
  target_compile_features(dg_core_loop PUBLIC cxx_std_17)
  set_target_properties(dg_core_loop PROPERTIES CXX_EXTENSIONS OFF)
  set(_dg_runtime_core_target dg_core_loop)
endif()

if(NOT TARGET dg_text)
  add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../../src/text
                   ${CMAKE_CURRENT_BINARY_DIR}/dg_text)
endif()
if(NOT TARGET dg_avsync)
  add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../../src/avsync
                   ${CMAKE_CURRENT_BINARY_DIR}/dg_avsync)
endif()
if(NOT TARGET dg_video_runtime)
  add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../../src/runtime
                   ${CMAKE_CURRENT_BINARY_DIR}/dg_video_runtime)
endif()

add_executable(dg_runtime_tests
  runtime_tests.cpp
  service_tests.cpp
  audio_tests.cpp
  av_runtime_tests.cpp
)
target_link_libraries(dg_runtime_tests PRIVATE
  dg_video_runtime dg_avsync dg_video dg_render dg_text dg::audio dg::platform
  ${_dg_runtime_core_target})
target_compile_definitions(dg_runtime_tests PRIVATE
  DG_PREPARED_MANIFEST_PATH="${CMAKE_CURRENT_SOURCE_DIR}/../../analysis/video/prepared_movies_manifest.json")
if(MSVC)
  target_compile_options(dg_runtime_tests PRIVATE /W4 /permissive- /utf-8 /Zc:__cplusplus)
else()
  target_compile_options(dg_runtime_tests PRIVATE -Wall -Wextra -Wpedantic)
endif()

add_test(NAME dg_runtime_tests
  COMMAND dg_runtime_tests
          --timing-report ${CMAKE_CURRENT_BINARY_DIR}/runtime_timing_report.txt)

# Task s10: VideoService <-> Ps4VideoPresenter bridge tests (separate
# executable so the r25 dg_runtime_tests check count/hash stays pinned).
add_executable(dg_ps4_video_presentation_tests
  ps4_video_presentation_tests.cpp
)
target_link_libraries(dg_ps4_video_presentation_tests PRIVATE
  dg_video_runtime dg_avsync dg_video dg_render dg_text dg::audio dg::platform
  ${_dg_runtime_core_target})
if(MSVC)
  target_compile_options(dg_ps4_video_presentation_tests PRIVATE
    /W4 /permissive- /utf-8 /Zc:__cplusplus)
else()
  target_compile_options(dg_ps4_video_presentation_tests PRIVATE
    -Wall -Wextra -Wpedantic)
endif()

add_test(NAME dg_ps4_video_presentation_tests
  COMMAND dg_ps4_video_presentation_tests)

# Task fix05 (agent-1): fail-closed manifest-vs-payload verification
# (bytes/SHA-256 + real ISO-BMFF parse: dims/frames/fps/duration/H.264
# profile+level/sync samples/AAC audio). Deterministic DGFV/malformed tests
# always run; real-media manifest verification is env-gated
# (DG_VIDEO_VERIFY_TEST_MANIFEST / DG_VIDEO_VERIFY_TEST_MOVIES) and the same
# binary acts as a manifest verifier CLI (--manifest ... --movies-root ...).
add_executable(dg_video_payload_verify_tests
  video_payload_verify_tests.cpp
)
target_link_libraries(dg_video_payload_verify_tests PRIVATE
  dg_video_runtime dg_avsync dg_video dg_render dg_text dg::audio dg::platform
  ${_dg_runtime_core_target})
if(MSVC)
  target_compile_options(dg_video_payload_verify_tests PRIVATE
    /W4 /permissive- /utf-8 /Zc:__cplusplus)
else()
  target_compile_options(dg_video_payload_verify_tests PRIVATE
    -Wall -Wextra -Wpedantic)
endif()

add_test(NAME dg_video_payload_verify_tests
  COMMAND dg_video_payload_verify_tests)

# Task fix05 (agent-43): production movie audio playback chain
# (Mp4MovieAudioPcmSource -> MovieAudioGrainFeeder -> MovieAudioPlayback ->
# mixMovieAudio -> VideoService lifecycle). Separate executable so the pinned
# dg_runtime_tests check count/hash stays untouched. Real-media tests are
# env-gated: DG_VIDEO_ORIGINAL_DIR (shipping originals) and optional
# DG_VIDEO_MOVIE_DIR (prepared uniform720 pack); without them only the
# fail-closed contract runs.
add_executable(dg_movie_audio_playback_tests
  movie_audio_playback_tests.cpp
)
target_link_libraries(dg_movie_audio_playback_tests PRIVATE
  dg_video_runtime dg_avsync dg_video dg_render dg_text dg::audio dg::platform
  ${_dg_runtime_core_target})
if(MSVC)
  target_compile_options(dg_movie_audio_playback_tests PRIVATE
    /W4 /permissive- /utf-8 /Zc:__cplusplus)
else()
  target_compile_options(dg_movie_audio_playback_tests PRIVATE
    -Wall -Wextra -Wpedantic)
endif()

add_test(NAME dg_movie_audio_playback_tests
  COMMAND dg_movie_audio_playback_tests)
