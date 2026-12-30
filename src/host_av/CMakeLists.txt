# Host real audio/video playback path (p74).
#
# Host-only library + CLI that plays the real converted bundle assets:
#   * H.264/AAC MP4 movies through VideoService -> HostMp4VideoSource (FFmpeg
#     CLI) -> AvRuntime (AudioMasterClock) and the movie's decoded AAC track;
#   * converted PCM packs through AssetRegistry -> AudioService (CueController,
#     BGM/SE/Voice cues, ducking, buses).
# PS4 builds reuse the underlying interfaces (VideoSource, VideoFrameUploader,
# AudioService::renderCallback, AvRuntime) with the Orbis backends instead.
if(DG_TARGET_PS4)
  message(STATUS "dg_host_av: skipped on PS4 target (host FFmpeg CLI path)")
  return()
endif()

add_library(dg_host_av STATIC
  host_av_player.cpp
  host_movie_audio.cpp
)
add_library(dg::host_av ALIAS dg_host_av)

target_include_directories(dg_host_av PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_compile_features(dg_host_av PUBLIC cxx_std_17)
set_target_properties(dg_host_av PROPERTIES CXX_EXTENSIONS OFF)

get_filename_component(_dg_host_av_repo_root "${CMAKE_CURRENT_SOURCE_DIR}/../.." ABSOLUTE)
target_compile_definitions(dg_host_av PRIVATE
  DG_HOST_AV_REPO_ROOT="${_dg_host_av_repo_root}"
)

set(_dg_host_av_core_target dg_core_state)
if(NOT TARGET dg_core_state)
  set(_dg_host_av_core_target dg_core_loop)
endif()

target_link_libraries(dg_host_av
  PUBLIC
    dg_video_runtime
    dg_avsync
    dg_video
    dg_render
    dg_text
    dg_audio_service
    dg_audio
    dgpack
    dg_platform
    ${_dg_host_av_core_target}
)
if(TARGET dg_warnings)
  target_link_libraries(dg_host_av PRIVATE dg_warnings)
endif()

if(MSVC)
  target_compile_options(dg_host_av PRIVATE /W4 /permissive- /utf-8 /Zc:__cplusplus)
else()
  target_compile_options(dg_host_av PRIVATE -Wall -Wextra -Wpedantic)
endif()

# Host A/V playback CLI (deterministic offline playback + WAV capture).
add_executable(dg_host_av_cli host_av_cli.cpp)
target_link_libraries(dg_host_av_cli PRIVATE dg_host_av)
target_compile_features(dg_host_av_cli PRIVATE cxx_std_17)
set_target_properties(dg_host_av_cli PROPERTIES CXX_EXTENSIONS OFF)
get_filename_component(_dg_host_av_cli_repo_root "${CMAKE_CURRENT_SOURCE_DIR}/../.." ABSOLUTE)
target_compile_definitions(dg_host_av_cli PRIVATE
  DG_HOST_AV_REPO_ROOT="${_dg_host_av_cli_repo_root}"
)
if(TARGET dg_warnings)
  target_link_libraries(dg_host_av_cli PRIVATE dg_warnings)
endif()
