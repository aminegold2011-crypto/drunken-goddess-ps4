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
#   DG_VIDEO_ENABLE_FFMPEG (default ON)
#                          compiles the FFmpeg software decode hook
#                          (ps4_ffmpeg_hook.cpp) when FFmpeg development files
#                          are found: explicit DG_FFMPEG_INCLUDE_DIR and
#                          DG_FFMPEG_LIBRARY_DIR (plus
#                          DG_FFMPEG_EXTRA_LINK_LIBRARIES for static FFmpeg) or
#                          a system FFmpeg installation. When FFmpeg is absent
#                          the hook is left out with a configure status message
#                          so dependency-free host builds keep working (enable
#                          DG_VIDEO_ENABLE_OPENH264 for the bundled decoder).
#   DG_VIDEO_ENABLE_OPENH264=ON
#                          compiles the self-contained OpenH264 software decode
#                          hook (ps4_openh264_hook.cpp) over the in-tree MP4
#                          demuxer (mp4_demuxer.cpp, always built). Requires
#                          DG_OPENH264_INCLUDE_DIR (contains codec_api.h) and
#                          DG_OPENH264_LIBRARY (static archive built by
#                          scripts/ps4/ci/build-openh264.sh; semicolon-separated
#                          list also accepted).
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
set(_dg_video_enable_ffmpeg_default ON)
set(DG_VIDEO_ENABLE_FFMPEG ${_dg_video_enable_ffmpeg_default} CACHE BOOL
    "Compile the FFmpeg software video decode hook when FFmpeg is found")
set(DG_FFMPEG_INCLUDE_DIR "" CACHE PATH
    "FFmpeg include directory (contains libavcodec/avcodec.h)")
set(DG_FFMPEG_LIBRARY_DIR "" CACHE PATH
    "FFmpeg library directory (contains libavformat/libavcodec/libswscale/libavutil)")
set(DG_FFMPEG_EXTRA_LINK_LIBRARIES "" CACHE STRING
    "Extra linker libraries/flags required by static FFmpeg dependencies")
option(DG_VIDEO_ENABLE_OPENH264
       "Compile the self-contained OpenH264 software video decode hook" OFF)
set(DG_OPENH264_INCLUDE_DIR "" CACHE PATH
    "OpenH264 include directory (contains codec_api.h)")
set(DG_OPENH264_LIBRARY "" CACHE STRING
    "OpenH264 static library path(s) (semicolon-separated list allowed)")

set(_dg_video_sources
  audio_clock.cpp
  host_sources.cpp
  movie_audio_output.cpp
  mp4_demuxer.cpp
  ps4_audio_clock.cpp
  ps4_decode_hook.cpp
  ps4_ffmpeg_hook.cpp
  ps4_openh264_hook.cpp
  ps4_frame_pacer.cpp
  ps4_timing.cpp
  ps4_video_decoder_selection.cpp
  ps4_videoout.cpp
  video_convert.cpp
  video_player.cpp
  video_types.cpp
  video_uploader.cpp
)
if(NOT DG_TARGET_PS4)
  # Host-only real MP4 decode source through the FFmpeg CLI (p74). PS4 builds
  # use the Ps4VideoDecodeHook/OpenH264 path instead.
  list(APPEND _dg_video_sources host_mp4_source.cpp)
endif()
add_library(dg_video STATIC ${_dg_video_sources})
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
    HINTS "${DG_FFMPEG_INCLUDE_DIR}")
  set(_dg_ffmpeg_missing "")
  if (NOT DG_FFMPEG_AVCODEC_INCLUDE_DIR)
    list(APPEND _dg_ffmpeg_missing "libavcodec/avcodec.h")
  endif()
  foreach(_dg_fflib avformat avcodec swscale avutil)
    find_library(DG_FFMPEG_${_dg_fflib}_LIBRARY
      NAMES ${_dg_fflib}
      HINTS "${DG_FFMPEG_LIBRARY_DIR}")
    if (NOT DG_FFMPEG_${_dg_fflib}_LIBRARY)
      list(APPEND _dg_ffmpeg_missing "${_dg_fflib}")
    endif()
  endforeach()
  set(_dg_video_ffmpeg_found OFF)
  if (_dg_ffmpeg_missing)
    if (DG_FFMPEG_INCLUDE_DIR OR DG_FFMPEG_LIBRARY_DIR)
      message(FATAL_ERROR
        "DG_VIDEO_ENABLE_FFMPEG could not find FFmpeg under the supplied "
        "DG_FFMPEG_INCLUDE_DIR/DG_FFMPEG_LIBRARY_DIR (missing: ${_dg_ffmpeg_missing}); "
        "point both at a complete FFmpeg development tree.")
    endif()
    message(STATUS
      "dg_video: FFmpeg development files not found (missing: ${_dg_ffmpeg_missing}); "
      "the FFmpeg software decode hook is not compiled. Install FFmpeg development "
      "files or pass -DDG_FFMPEG_INCLUDE_DIR=... and -DDG_FFMPEG_LIBRARY_DIR=... "
      "to enable it, or pass -DDG_VIDEO_ENABLE_OPENH264=ON for the in-tree OpenH264 hook.")
  else()
    set(_dg_video_ffmpeg_found ON)
  endif()
  if (_dg_video_ffmpeg_found)
    target_compile_definitions(dg_video PRIVATE DG_VIDEO_ENABLE_FFMPEG=1)
    target_include_directories(dg_video SYSTEM PRIVATE "${DG_FFMPEG_AVCODEC_INCLUDE_DIR}")
    target_link_libraries(dg_video PRIVATE
      "${DG_FFMPEG_avformat_LIBRARY}"
      "${DG_FFMPEG_avcodec_LIBRARY}"
      "${DG_FFMPEG_swscale_LIBRARY}"
      "${DG_FFMPEG_avutil_LIBRARY}")
    if (DG_FFMPEG_EXTRA_LINK_LIBRARIES)
      separate_arguments(_dg_ffmpeg_extra NATIVE_COMMAND "${DG_FFMPEG_EXTRA_LINK_LIBRARIES}")
      target_link_libraries(dg_video PRIVATE ${_dg_ffmpeg_extra})
    endif()
    message(STATUS "dg_video: FFmpeg software decode hook enabled (${DG_FFMPEG_AVCODEC_INCLUDE_DIR})")
  endif()
endif()

if (DG_VIDEO_ENABLE_OPENH264)
  # Resolve the explicit OpenH264 include directory without relying on
  # find_path alone: cross toolchains (cmake/toolchains/ps4.cmake) set
  # CMAKE_FIND_ROOT_PATH_MODE_INCLUDE=ONLY, which hides host paths such as
  # the fetched OpenH264 checkout outside the Orbis sysroot.
  set(DG_OPENH264_API_INCLUDE_DIR "")
  if (DG_OPENH264_INCLUDE_DIR)
    if (EXISTS "${DG_OPENH264_INCLUDE_DIR}/codec_api.h")
      set(DG_OPENH264_API_INCLUDE_DIR "${DG_OPENH264_INCLUDE_DIR}")
    else()
      foreach(_dg_oh264_suffix codec/api/wels wels api)
        if (EXISTS "${DG_OPENH264_INCLUDE_DIR}/${_dg_oh264_suffix}/codec_api.h")
          set(DG_OPENH264_API_INCLUDE_DIR
              "${DG_OPENH264_INCLUDE_DIR}/${_dg_oh264_suffix}")
          break()
        endif()
      endforeach()
    endif()
  endif()
  if (NOT DG_OPENH264_API_INCLUDE_DIR)
    find_path(DG_OPENH264_API_INCLUDE_DIR
      NAMES codec_api.h
      HINTS "${DG_OPENH264_INCLUDE_DIR}"
      PATH_SUFFIXES codec/api/wels wels api
      NO_CMAKE_FIND_ROOT_PATH)
  endif()
  if (NOT DG_OPENH264_API_INCLUDE_DIR)
    message(FATAL_ERROR
      "DG_VIDEO_ENABLE_OPENH264=ON requires -DDG_OPENH264_INCLUDE_DIR=<OpenH264 include dir containing codec_api.h>")
  endif()
  if (NOT DG_OPENH264_LIBRARY)
    message(FATAL_ERROR
      "DG_VIDEO_ENABLE_OPENH264=ON requires -DDG_OPENH264_LIBRARY=<libdg_openh264.a> (built by scripts/ps4/ci/build-openh264.sh)")
  endif()
  foreach(_dg_oh264_lib IN LISTS DG_OPENH264_LIBRARY)
    if (NOT EXISTS "${_dg_oh264_lib}")
      message(FATAL_ERROR
        "DG_OPENH264_LIBRARY entry does not exist: ${_dg_oh264_lib}")
    endif()
  endforeach()
  target_compile_definitions(dg_video PRIVATE DG_VIDEO_ENABLE_OPENH264=1)
  target_include_directories(dg_video SYSTEM PRIVATE "${DG_OPENH264_API_INCLUDE_DIR}")
  target_link_libraries(dg_video PRIVATE ${DG_OPENH264_LIBRARY})
  if (UNIX)
    find_package(Threads REQUIRED)
    target_link_libraries(dg_video PRIVATE Threads::Threads)
  endif()
  message(STATUS "dg_video: OpenH264 software decode hook enabled (${DG_OPENH264_API_INCLUDE_DIR})")
endif()
