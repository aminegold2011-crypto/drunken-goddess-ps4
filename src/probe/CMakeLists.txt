cmake_minimum_required(VERSION 3.16)

# Standalone PS4 device validation payload (task s15).
#
# One executable target, dg_ps4_probe:
#   * host builds compile ps4_probe_host_fakes.cpp and run marker-safe offline
#     checks; --mode device is refused on host.
#   * PS4 payload builds compile the real OpenOrbis backends through
#     dg_audio/dg_input/dg_video and define DG_PROBE_DEVICE_BACKENDS=1 so
#     --mode device/auto drives AudioOut, scePad/UserService and VideoOut.
set(_dg_probe_ps4_target OFF)
if(DG_TARGET_PS4 OR CMAKE_SYSTEM_NAME STREQUAL "Orbis" OR CMAKE_SYSTEM_NAME STREQUAL "PS4")
  set(_dg_probe_ps4_target ON)
endif()

add_executable(dg_ps4_probe
  probe_main.cpp
  ps4_probe_core.cpp
)

if(_dg_probe_ps4_target)
  # Real device backends selected by the dependency libraries on PS4 targets.
  target_compile_definitions(dg_ps4_probe PRIVATE DG_PROBE_DEVICE_BACKENDS=1)
else()
  target_sources(dg_ps4_probe PRIVATE ps4_probe_host_fakes.cpp)
endif()

target_include_directories(dg_ps4_probe PRIVATE
  "${CMAKE_CURRENT_SOURCE_DIR}/.."
)
target_compile_features(dg_ps4_probe PRIVATE cxx_std_17)
set_target_properties(dg_ps4_probe PROPERTIES
  CXX_EXTENSIONS OFF
  POSITION_INDEPENDENT_CODE ON
)

# dg_audio/dg_input/dg_video carry their OpenOrbis include dirs and Sce* link
# libraries publicly when their PS4 backends are enabled (the root PS4
# cross-compile passes DG_VIDEO_PS4_ORBIS=ON + DG_OPENORBIS_INCLUDE_DIR).
target_link_libraries(dg_ps4_probe PRIVATE
  dg_platform
  dg_audio
  dg_input
  dg_video
  dg_warnings
)

if(_dg_probe_ps4_target)
  # PS4 integration hooks (mirrors dg_vertical_slice in src/slice/CMakeLists.txt).
  if(DEFINED PS4_LINKER_SCRIPT AND PS4_LINKER_SCRIPT)
    target_link_options(dg_ps4_probe PRIVATE "-Wl,-T,${PS4_LINKER_SCRIPT}")
  endif()
  if(DEFINED PS4_EXTRA_LINK_LIBRARIES AND PS4_EXTRA_LINK_LIBRARIES)
    target_link_libraries(dg_ps4_probe PRIVATE ${PS4_EXTRA_LINK_LIBRARIES})
  endif()
else()
  install(TARGETS dg_ps4_probe RUNTIME DESTINATION bin)
endif()
