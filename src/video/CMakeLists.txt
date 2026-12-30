# Standalone video playback library (C++17, no external dependencies by
# default). Can be added from a parent CMake project with
# add_subdirectory(src/video).
#
# Optional PS4 backends (see docs/ps4/video_backend.md):
#   DG_VIDEO_PS4_ORBIS=ON  compiles the OpenOrbis VideoOut / direct-memory
#                          bindings (ps4_videoout_orbis.cpp). Requires
#                          DG_OPENORBIS_INCLUDE_DIR (contains orbis/VideoOut.h).
#                          Defaults ON for PS4 targets configured with the
#                          OpenOrbis toolchain file (PS4_TOOLCHAIN/include has
#                          orbis/VideoOut.h), matching the platform/audio/input
#                          PS4 backend auto-selection; stays OFF on host builds.
#   DG_VIDEO_ENABLE_FFMPEG=ON
#                          compiles the FFmpeg software decode hook
#                          (ps4_ffmpeg_hook.cpp). Requires
#                          DG_FFMPEG_INCLUDE_DIR and DG_FFMPEG_LIBRARY_DIR (plus
#                          DG_FFMPEG_EXTRA_LINK_LIBRARIES for static FFmpeg).
#   DG_BUILD_PS4_VIDEO_DECODE_SMOKE=ON
#                          builds the real H.264/AAC decode + VideoOut console
#                          smoke ELF (dg_ps4_video_decode_smoke, task p63) from
#                          ps4/video_smoke_decode.cpp + ps4/video_smoke_main.cpp.
#                          Defaults ON for PS4/Orbis builds with FFmpeg + OpenOrbis
#                          VideoOut enabled.
set(_dg_video_ps4_orbis_default OFF)
if(CMAKE_SYSTEM_NAME STREQUAL "Orbis" OR CMAKE_SYSTEM_NAME STREQUAL "PS4" OR DG_TARGET_PS4)
  if((PS4_TOOLCHAIN AND EXISTS "${PS4_TOOLCHAIN}/include/orbis/VideoOut.h") OR
     (DEFINED ENV{OO_PS4_TOOLCHAIN} AND EXISTS "$ENV{OO_PS4_TOOLCHAIN}/include/orbis/VideoOut.h") OR
     (OPENORBIS_INCLUDE_DIR AND EXISTS "${OPENORBIS_INCLUDE_DIR}/orbis/VideoOut.h") OR
     (DG_OPENORBIS_INCLUDE_DIR AND EXISTS "${DG_OPENORBIS_INCLUDE_DIR}/orbis/VideoOut.h"))
    set(_dg_video_ps4_orbis_default ON)
  endif()
endif()
option(DG_VIDEO_PS4_ORBIS
       "Compile the OpenOrbis VideoOut/direct-memory bindings" ${_dg_video_ps4_orbis_default})
set(DG_OPENORBIS_INCLUDE_DIR "" CACHE PATH
    "OpenOrbis include/ directory (contains orbis/VideoOut.h)")
option(DG_VIDEO_ENABLE_FFMPEG
       "Compile the FFmpeg software video decode hook" OFF)
set(DG_FFMPEG_INCLUDE_DIR "" CACHE PATH
    "FFmpeg include directory (contains libavcodec/avcodec.h)")
set(DG_FFMPEG_LIBRARY_DIR "" CACHE PATH
    "FFmpeg library directory (contains libavformat/libavcodec/libswscale/libavutil)")
set(DG_FFMPEG_EXTRA_LINK_LIBRARIES "" CACHE STRING
    "Extra linker libraries/flags required by static FFmpeg dependencies")

add_library(dg_video STATIC
  audio_clock.cpp
  host_sources.cpp
  ps4_audio_clock.cpp
  ps4_decode_hook.cpp
  ps4_ffmpeg_hook.cpp
  ps4_frame_pacer.cpp
  ps4_timing.cpp
  ps4_video_decoder_selection.cpp
  ps4_videoout.cpp
  video_convert.cpp
  video_player.cpp
  video_types.cpp
  video_uploader.cpp
)
add_library(dg::video ALIAS dg_video)

target_include_directories(dg_video PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}>
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/..>
  $<INSTALL_INTERFACE:include>
)
target_compile_features(dg_video PUBLIC cxx_std_17)

if (MSVC)
  target_compile_options(dg_video PRIVATE /W4 /permissive-)
else()
  target_compile_options(dg_video PRIVATE -Wall -Wextra -Wpedantic)
endif()

if (DG_VIDEO_PS4_ORBIS)
  find_path(DG_OPENORBIS_VIDEOOUT_HEADER
    NAMES VideoOut.h
    HINTS
      "${DG_OPENORBIS_INCLUDE_DIR}"
      "${OPENORBIS_INCLUDE_DIR}"
      "${PS4_TOOLCHAIN}/include"
      "$ENV{DG_OPENORBIS_INCLUDE_DIR}"
      "$ENV{OPENORBIS_INCLUDE_DIR}"
      "$ENV{OO_PS4_TOOLCHAIN}/include"
      "$ENV{OPENORBIS_ROOT}/include"
    PATH_SUFFIXES orbis)
  if (NOT DG_OPENORBIS_VIDEOOUT_HEADER)
    message(FATAL_ERROR
      "DG_VIDEO_PS4_ORBIS=ON requires -DDG_OPENORBIS_INCLUDE_DIR=<path to OpenOrbis include/> (orbis/VideoOut.h not found)")
  endif()
  get_filename_component(_dg_orbis_dir "${DG_OPENORBIS_VIDEOOUT_HEADER}" DIRECTORY)
  get_filename_component(_dg_orbis_include_root "${_dg_orbis_dir}" DIRECTORY)
  target_sources(dg_video PRIVATE ps4_videoout_orbis.cpp)
  target_compile_definitions(dg_video PRIVATE DG_VIDEO_PS4_ORBIS=1)
  target_include_directories(dg_video SYSTEM PRIVATE "${_dg_orbis_include_root}")
  if(CMAKE_SYSTEM_NAME STREQUAL "Orbis" OR CMAKE_SYSTEM_NAME STREQUAL "PS4" OR DG_TARGET_PS4)
    # ps4_videoout_orbis.cpp calls sceVideoOut* and sceGnmSubmitDone; link the
    # OpenOrbis stub libraries so PS4 executables that pull the bindings in
    # resolve them (mirrors dg_audio's SceAudioOut and dg_input's ScePad).
    target_link_libraries(dg_video PUBLIC SceVideoOut SceGnmDriver)
  endif()
  message(STATUS "dg_video: OpenOrbis VideoOut backend enabled (${_dg_orbis_include_root})")
endif()

if (DG_VIDEO_ENABLE_FFMPEG)
  find_path(DG_FFMPEG_AVCODEC_INCLUDE_DIR
    NAMES libavcodec/avcodec.h
    HINTS "${DG_FFMPEG_INCLUDE_DIR}"
    NO_CMAKE_FIND_ROOT_PATH)
  if (NOT DG_FFMPEG_AVCODEC_INCLUDE_DIR)
    message(FATAL_ERROR
      "DG_VIDEO_ENABLE_FFMPEG=ON requires -DDG_FFMPEG_INCLUDE_DIR=<FFmpeg include dir>")
  endif()
  foreach(_dg_fflib avformat avcodec swscale swresample avutil)
    find_library(DG_FFMPEG_${_dg_fflib}_LIBRARY
      NAMES ${_dg_fflib}
      HINTS "${DG_FFMPEG_LIBRARY_DIR}"
      NO_CMAKE_FIND_ROOT_PATH)
    if (NOT DG_FFMPEG_${_dg_fflib}_LIBRARY)
      message(FATAL_ERROR
        "DG_VIDEO_ENABLE_FFMPEG=ON could not find ${_dg_fflib}; set -DDG_FFMPEG_LIBRARY_DIR=<FFmpeg lib dir>")
    endif()
  endforeach()
  target_compile_definitions(dg_video PRIVATE DG_VIDEO_ENABLE_FFMPEG=1)
  target_include_directories(dg_video SYSTEM PRIVATE "${DG_FFMPEG_AVCODEC_INCLUDE_DIR}")
  target_link_libraries(dg_video PRIVATE
    "${DG_FFMPEG_avformat_LIBRARY}"
    "${DG_FFMPEG_avcodec_LIBRARY}"
    "${DG_FFMPEG_swscale_LIBRARY}"
    "${DG_FFMPEG_swresample_LIBRARY}"
    "${DG_FFMPEG_avutil_LIBRARY}")
  if (DG_FFMPEG_EXTRA_LINK_LIBRARIES)
    separate_arguments(_dg_ffmpeg_extra NATIVE_COMMAND "${DG_FFMPEG_EXTRA_LINK_LIBRARIES}")
    target_link_libraries(dg_video PRIVATE ${_dg_ffmpeg_extra})
  endif()
  message(STATUS "dg_video: FFmpeg software decode hook enabled (${DG_FFMPEG_AVCODEC_INCLUDE_DIR})")
endif()

set(_dg_video_decode_smoke_default OFF)
if ((CMAKE_SYSTEM_NAME STREQUAL "Orbis" OR CMAKE_SYSTEM_NAME STREQUAL "PS4" OR DG_TARGET_PS4) AND
    DG_VIDEO_ENABLE_FFMPEG AND DG_VIDEO_PS4_ORBIS)
  set(_dg_video_decode_smoke_default ON)
endif()
option(DG_BUILD_PS4_VIDEO_DECODE_SMOKE
       "Build the PS4 H.264/AAC decode + VideoOut console smoke ELF (p63)"
       ${_dg_video_decode_smoke_default})
if (DG_BUILD_PS4_VIDEO_DECODE_SMOKE)
  if (NOT DG_VIDEO_ENABLE_FFMPEG OR NOT DG_VIDEO_PS4_ORBIS)
    message(FATAL_ERROR
      "DG_BUILD_PS4_VIDEO_DECODE_SMOKE=ON requires DG_VIDEO_ENABLE_FFMPEG=ON and DG_VIDEO_PS4_ORBIS=ON")
  endif()
  add_executable(dg_ps4_video_decode_smoke
    ps4/video_smoke_decode.cpp
    ps4/video_smoke_main.cpp
    ps4/ffmpeg_orbis_compat.cpp
  )
  target_include_directories(dg_ps4_video_decode_smoke PRIVATE
    "${CMAKE_CURRENT_SOURCE_DIR}"
    "${CMAKE_CURRENT_SOURCE_DIR}/.."
    "${DG_FFMPEG_INCLUDE_DIR}"
  )
  target_compile_features(dg_ps4_video_decode_smoke PRIVATE cxx_std_17)
  target_link_libraries(dg_ps4_video_decode_smoke PRIVATE dg_video)
  if (CMAKE_CXX_COMPILER_ID MATCHES "Clang|GNU")
    target_compile_options(dg_ps4_video_decode_smoke PRIVATE -Wall -Wextra)
  endif()
  if (DEFINED PS4_LINKER_SCRIPT AND PS4_LINKER_SCRIPT)
    target_link_options(dg_ps4_video_decode_smoke PRIVATE "-Wl,-T,${PS4_LINKER_SCRIPT}")
  endif()
  if (DEFINED PS4_EXTRA_LINK_LIBRARIES AND PS4_EXTRA_LINK_LIBRARIES)
    target_link_libraries(dg_ps4_video_decode_smoke PRIVATE ${PS4_EXTRA_LINK_LIBRARIES})
  endif()
endif()
