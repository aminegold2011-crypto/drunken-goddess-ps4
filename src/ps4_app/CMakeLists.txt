cmake_minimum_required(VERSION 3.16)

# s12: PS4 runtime entry facade (host-testable) + concrete PS4 runtime ports.
# The facade is always built; ps4_runtime_ports.cpp is compiled only for
# DG_TARGET_PS4 and pulls the OpenOrbis-backed platform/audio/input/video/
# render/runtime/persistence/asset services together behind RuntimePorts.
add_library(dg_ps4_app STATIC
  runtime_facade.cpp
  device_markers.cpp
)
add_library(dg::ps4_app ALIAS dg_ps4_app)
target_include_directories(dg_ps4_app PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_compile_features(dg_ps4_app PUBLIC cxx_std_17)
set_target_properties(dg_ps4_app PROPERTIES CXX_EXTENSIONS OFF)
# device_markers.cpp wires the canonical device marker formatters plus the
# save round-trip/recovery and console-command checks through the real
# persistence/telemetry modules on host and PS4 targets.
target_link_libraries(dg_ps4_app PUBLIC dg_core PRIVATE dg_warnings dg_persistence)

if(DG_TARGET_PS4)
  target_sources(dg_ps4_app PRIVATE ps4_runtime_ports.cpp)
  target_link_libraries(dg_ps4_app PUBLIC
    dg_platform
    dg_audio
    dg_input
    dg_video
    dg_render
    dg_video_runtime
    dg_persistence
    dgpack
  )
  if(DG_VIDEO_PS4_ORBIS)
    target_compile_definitions(dg_ps4_app PRIVATE DG_PS4_APP_HAVE_VIDEOOUT_ORBIS=1)
  endif()
endif()
