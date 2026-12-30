# A/V sync master clock and presentation scheduler (task r09, C++17).
#
# Expects these targets to exist before add_subdirectory(src/avsync):
#   dg_video, dg_render, dg::platform, dg::audio
# and a fixed-step core target: dg_core_state (root build, src/CMakeLists.txt)
# or dg_core_loop (standalone tests/avsync/CMakeLists.txt).
add_library(dg_avsync STATIC
  platform_timer.cpp
  audio_master_clock.cpp
  video_clock_bridge.cpp
  presentation_scheduler.cpp
  renderer_video_uploader.cpp
  runtime_integration.cpp
)
add_library(dg::avsync ALIAS dg_avsync)

target_include_directories(dg_avsync PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_compile_features(dg_avsync PUBLIC cxx_std_17)
set_target_properties(dg_avsync PROPERTIES CXX_EXTENSIONS OFF)

if(TARGET dg_core_state)
  set(_dg_avsync_core_target dg_core_state)
elseif(TARGET dg_core_loop)
  set(_dg_avsync_core_target dg_core_loop)
else()
  message(FATAL_ERROR "dg_avsync requires a dg_core_state or dg_core_loop target (define it before add_subdirectory(src/avsync))")
endif()

target_link_libraries(dg_avsync
  PUBLIC dg_video dg_render dg::platform
  PRIVATE dg::audio ${_dg_avsync_core_target}
)

if(MSVC)
  target_compile_options(dg_avsync PRIVATE /W4 /permissive-)
else()
  target_compile_options(dg_avsync PRIVATE -Wall -Wextra -Wpedantic)
endif()
