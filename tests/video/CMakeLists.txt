cmake_minimum_required(VERSION 3.16)

if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(dg_video_tests LANGUAGES CXX)
  set(CMAKE_CXX_STANDARD 17)
  set(CMAKE_CXX_STANDARD_REQUIRED ON)
  set(CMAKE_CXX_EXTENSIONS OFF)
  enable_testing()
endif()

# Optional backends for the standalone test project:
#   -DDG_VIDEO_ENABLE_FFMPEG=ON -DDG_FFMPEG_INCLUDE_DIR=... -DDG_FFMPEG_LIBRARY_DIR=...
#   -DDG_VIDEO_PS4_ORBIS=ON -DDG_OPENORBIS_INCLUDE_DIR=...
# Defaults keep the host build dependency-free.
option(DG_VIDEO_PS4_ORBIS
       "Compile the OpenOrbis VideoOut/direct-memory bindings" OFF)
set(DG_OPENORBIS_INCLUDE_DIR "" CACHE PATH
    "OpenOrbis include/ directory (contains orbis/VideoOut.h)")
option(DG_VIDEO_ENABLE_FFMPEG
       "Compile the FFmpeg software video decode hook when FFmpeg is found" ON)
set(DG_FFMPEG_INCLUDE_DIR "" CACHE PATH
    "FFmpeg include directory (contains libavcodec/avcodec.h)")
set(DG_FFMPEG_LIBRARY_DIR "" CACHE PATH
    "FFmpeg library directory")
set(DG_FFMPEG_EXTRA_LINK_LIBRARIES "" CACHE STRING
    "Extra linker libraries/flags required by static FFmpeg dependencies")
option(DG_VIDEO_ENABLE_OPENH264
       "Compile the self-contained OpenH264 software video decode hook" OFF)
set(DG_OPENH264_INCLUDE_DIR "" CACHE PATH
    "OpenH264 include directory (contains codec_api.h)")
set(DG_OPENH264_LIBRARY "" CACHE STRING
    "OpenH264 static library path(s) (semicolon-separated list allowed)")
option(DG_VIDEO_ENABLE_AAC
       "Compile the in-tree FDK-AAC AAC-LC decoder wrapper" OFF)
set(DG_AAC_INCLUDE_DIR "" CACHE PATH
    "FDK-AAC include directory (contains aacdecoder_lib.h)")
set(DG_AAC_LIBRARY "" CACHE STRING
    "FDK-AAC static library path(s) (semicolon-separated list allowed)")

if(NOT TARGET dg_video)
  add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../../src/video
                   ${CMAKE_CURRENT_BINARY_DIR}/dg_video)
endif()

add_executable(dg_video_tests video_tests.cpp)
target_link_libraries(dg_video_tests PRIVATE dg_video)
target_compile_features(dg_video_tests PRIVATE cxx_std_17)
if (MSVC)
  target_compile_options(dg_video_tests PRIVATE /W4 /permissive-)
else()
  target_compile_options(dg_video_tests PRIVATE -Wall -Wextra -Wpedantic)
endif()

add_test(NAME dg_video_tests COMMAND dg_video_tests)
add_executable(dg_video_ps4_tests
  ps4_test_main.cpp
  aac_decode_tests.cpp
  ps4_core_tests.cpp
  ps4_videoout_tests.cpp
  ps4_backend_tests.cpp
  video_convert_tests.cpp)
target_link_libraries(dg_video_ps4_tests PRIVATE dg_video)
if (MSVC)
  # C4127: CHECK(offsetof(...)) expands to a constant condition by design.
  # C4996: std::getenv is used only for the optional real-media test hook.
  target_compile_options(dg_video_ps4_tests PRIVATE /W4 /permissive- /wd4127 /wd4996)
else()
  target_compile_options(dg_video_ps4_tests PRIVATE -Wall -Wextra -Wpedantic)
endif()

add_test(NAME dg_video_ps4_tests COMMAND dg_video_ps4_tests)

add_executable(dg_movie_audio_tests ps4_movie_audio_tests.cpp)
target_link_libraries(dg_movie_audio_tests PRIVATE dg_video)
target_compile_features(dg_movie_audio_tests PRIVATE cxx_std_17)
if (MSVC)
  target_compile_options(dg_movie_audio_tests PRIVATE /W4 /permissive-)
else()
  target_compile_options(dg_movie_audio_tests PRIVATE -Wall -Wextra -Wpedantic)
endif()
add_test(NAME dg_movie_audio_tests COMMAND dg_movie_audio_tests)

# fix05 agent-43: production MovieAudioPcmSource over Mp4Demuxer + AacDecoder
# (path-based; drives VideoService movie audio). Real-media checks are
# env-gated (DG_VIDEO_ORIGINAL_DIR, DG_VIDEO_MOVIE_DIR); without a decoder
# build the binary still runs the fail-closed contract.
add_executable(dg_movie_audio_source_tests mp4_movie_audio_source_tests.cpp)
target_link_libraries(dg_movie_audio_source_tests PRIVATE dg_video)
target_compile_features(dg_movie_audio_source_tests PRIVATE cxx_std_17)
if (MSVC)
  target_compile_options(dg_movie_audio_source_tests PRIVATE /W4 /permissive-)
else()
  target_compile_options(dg_movie_audio_source_tests PRIVATE -Wall -Wextra -Wpedantic)
endif()
add_test(NAME dg_movie_audio_source_tests COMMAND dg_movie_audio_source_tests)

# fix05 owner agent-44: Mp4DemuxerAudioPcmSource (opened Mp4Demuxer + AacDecoder
# adapter) -> MovieAudioGrainFeeder + Ps4AudioOutClock tests. Renamed from
# mp4_movie_audio_source.* when merging agent-43's path-based production source.
add_executable(dg_movie_demuxer_audio_source_tests mp4_demuxer_audio_source_tests.cpp)
target_link_libraries(dg_movie_demuxer_audio_source_tests PRIVATE dg_video)
target_compile_features(dg_movie_demuxer_audio_source_tests PRIVATE cxx_std_17)
if (MSVC)
  target_compile_options(dg_movie_demuxer_audio_source_tests PRIVATE /W4 /permissive-)
else()
  target_compile_options(dg_movie_demuxer_audio_source_tests PRIVATE -Wall -Wextra -Wpedantic)
endif()
add_test(NAME dg_movie_demuxer_audio_source_tests COMMAND dg_movie_demuxer_audio_source_tests)

# Production audio-runtime callback integration test (fix05, agent-10): only
# when the root build has already defined dg_audio (tests/video is added after
# src/audio in the root CMakeLists). Standalone tests/video builds skip it.
if(TARGET dg_audio)
  add_executable(dg_movie_audio_runtime_tests movie_audio_runtime_tests.cpp)
  target_link_libraries(dg_movie_audio_runtime_tests PRIVATE dg_video dg_audio)
  target_compile_features(dg_movie_audio_runtime_tests PRIVATE cxx_std_17)
  if (MSVC)
    target_compile_options(dg_movie_audio_runtime_tests PRIVATE /W4 /permissive-)
  else()
    target_compile_options(dg_movie_audio_runtime_tests PRIVATE -Wall -Wextra -Wpedantic)
  endif()
  add_test(NAME dg_movie_audio_runtime_tests COMMAND dg_movie_audio_runtime_tests)
endif()
