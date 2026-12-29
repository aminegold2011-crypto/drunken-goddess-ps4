# Standalone video playback library (C++17, no external dependencies).
# Can be added from a parent CMake project with add_subdirectory(src/video).
add_library(dg_video STATIC
  audio_clock.cpp
  host_sources.cpp
  ps4_decode_hook.cpp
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
