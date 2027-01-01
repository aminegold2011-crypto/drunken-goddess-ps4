# PS4 direct GNM backend (OpenGNM + OpenOrbis) source selection.
#
# Host builds compile the shared ps4_gnm_backend.cpp/ps4_gnm_device_ps4.cpp
# (the device translation unit is a nullptr stub without DG_PS4_GNM) and the
# ps4_gcm_hooks.cpp nullptr hook, so createPs4GcmBackend() stays null on host.
# PS4 builds (top-level DG_TARGET_PS4 or CMAKE_SYSTEM_NAME == Orbis) default
# DG_RENDER_PS4_GNM=ON: they replace the hook with ps4_gnm_backend.cpp's
# createPs4GcmBackend(), compile the real OpenGNM/OpenOrbis device plus the
# VideoOut shim, and link OpenGNM + libSceGnmDriver + libSceVideoOut.
option(DG_RENDER_PS4_GNM
  "Build the real OpenGNM/OpenOrbis PS4 GNM backend on PS4 targets" ON)
set(DG_OPENGNM_INCLUDE_DIR "" CACHE PATH "OpenGNM include/ directory (PS4 GNM backend)")
set(DG_OPENORBIS_INCLUDE_DIR "" CACHE PATH "OpenOrbis include/ directory (PS4 GNM backend)")
set(DG_OPENGNM_LIBRARY "" CACHE FILEPATH "OpenGNM Orbis static library (libopengnm.a)")
set(DG_PS4_GNM_LINK_LIBRARIES "SceGnmDriver;SceVideoOut" CACHE STRING
  "PS4 system libraries linked by the OpenGNM/OpenOrbis GNM backend")
set(DG_PS4_SHADER_DIR "/app0/assets/shaders" CACHE PATH
  "Default on-console directory containing clear.frag.sb and dg_2d.*.sb")

set(DG_RENDER_PS4_GNM_BUILD OFF)
if((DG_TARGET_PS4 OR CMAKE_SYSTEM_NAME STREQUAL "Orbis") AND DG_RENDER_PS4_GNM)
  set(DG_RENDER_PS4_GNM_BUILD ON)
endif()

# The unified PS4 video presenter (task s10) lives in dg_render and implements
# the dg_video uploader contract, so dg_render depends on dg_video. The root
# build adds src/video before src/render; standalone builds of src/render or
# src/ui pull src/video in here so the target always exists.
if(NOT TARGET dg_video)
  add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../video
                   ${CMAKE_CURRENT_BINARY_DIR}/dg_video)
endif()

add_library(dg_render STATIC
  renderer.cpp
  image_io.cpp
  null_backend.cpp
  software_backend.cpp
  ps4/ps4_gnm_backend.cpp
  ps4/ps4_gnm_device_ps4.cpp
  ps4/ps4_video_presenter.cpp
  ps4/ps4_vulkan_hooks.cpp
)
target_link_libraries(dg_render PUBLIC dg_video)

if(DG_RENDER_PS4_GNM_BUILD)
  target_sources(dg_render PRIVATE ps4/gnm_videoout_ps4.cpp)
else()
  target_sources(dg_render PRIVATE ps4/ps4_gcm_hooks.cpp)
endif()

target_include_directories(dg_render PUBLIC
  ${CMAKE_CURRENT_SOURCE_DIR}/..
)

target_compile_features(dg_render PUBLIC cxx_std_17)

if(MSVC)
  target_compile_options(dg_render PRIVATE /W4 /permissive-)
else()
  target_compile_options(dg_render PRIVATE -Wall -Wextra -Wpedantic)
endif()

if(DG_RENDER_PS4_GNM_BUILD)
  # DG_PS4_SHADER_DIR is compiled into the PS4 ELF as the on-console default
  # shader directory (DG_PS4_DEFAULT_SHADER_DIR). MSYS/Git Bash rewrites
  # -DDG_PS4_SHADER_DIR=/app0/... into a host path such as
  # C:/Program Files/Git/app0/..., which does not exist on the console and makes
  # Ps4GnmBackend::initialize() fail to load clear.frag.sb. Fail the configure
  # instead of shipping a console-incompatible ELF.
  if(NOT DG_PS4_SHADER_DIR MATCHES "^/app0/")
    message(FATAL_ERROR
      "DG_PS4_SHADER_DIR must be an on-console /app0/... path, got "
      "'${DG_PS4_SHADER_DIR}'. On MSYS2/Git Bash, pass "
      "-DDG_PS4_SHADER_DIR=/app0/assets/shaders with "
      "MSYS2_ARG_CONV_EXCL=-DDG_PS4_SHADER_DIR= (or omit the flag to use the "
      "CMake default /app0/assets/shaders).")
  endif()
  if(NOT DG_OPENGNM_INCLUDE_DIR OR NOT DG_OPENORBIS_INCLUDE_DIR OR NOT DG_OPENGNM_LIBRARY)
    message(FATAL_ERROR
      "PS4 GNM backend build requires -DDG_OPENGNM_INCLUDE_DIR=<opengnm/include> "
      "-DDG_OPENORBIS_INCLUDE_DIR=<openorbis/include> "
      "-DDG_OPENGNM_LIBRARY=<libopengnm.a> "
      "(or pass -DDG_RENDER_PS4_GNM=OFF to keep the nullptr GCM hook stub).")
  endif()
  target_compile_definitions(dg_render PUBLIC DG_PS4_GNM=1)
  target_compile_definitions(dg_render PRIVATE
    DG_PS4_DEFAULT_SHADER_DIR="${DG_PS4_SHADER_DIR}")
  target_include_directories(dg_render PRIVATE
    "${DG_OPENGNM_INCLUDE_DIR}"
    "${DG_OPENORBIS_INCLUDE_DIR}")
  target_link_libraries(dg_render PUBLIC
    "${DG_OPENGNM_LIBRARY}"
    ${DG_PS4_GNM_LINK_LIBRARIES})

  # First-light driver (clear + triangle through dg::render::Renderer on the
  # PS4 GNM backend). It needs the PSBC .sb files at runtime; see README.md.
  add_executable(dg_ps4_firstlight ps4/ps4_firstlight_main.cpp)
  target_link_libraries(dg_ps4_firstlight PRIVATE dg_render)
  if(DEFINED PS4_LINKER_SCRIPT AND PS4_LINKER_SCRIPT)
    target_link_options(dg_ps4_firstlight PRIVATE "-Wl,-T,${PS4_LINKER_SCRIPT}")
  endif()
  if(DEFINED PS4_EXTRA_LINK_LIBRARIES AND PS4_EXTRA_LINK_LIBRARIES)
    target_link_libraries(dg_ps4_firstlight PRIVATE ${PS4_EXTRA_LINK_LIBRARIES})
  endif()

  # Unified video presenter smoke driver (task s10): feeds synthetic YUV420p /
  # NV12 frames through Ps4VideoPresenter into the GNM device (triple-buffered
  # async flips) with a software UI overlay drawn on top. Same runtime inputs
  # as dg_ps4_firstlight.
  add_executable(dg_ps4_video_smoke ps4/ps4_video_smoke_main.cpp)
  target_link_libraries(dg_ps4_video_smoke PRIVATE dg_render)
  if(DEFINED PS4_LINKER_SCRIPT AND PS4_LINKER_SCRIPT)
    target_link_options(dg_ps4_video_smoke PRIVATE "-Wl,-T,${PS4_LINKER_SCRIPT}")
  endif()
  if(DEFINED PS4_EXTRA_LINK_LIBRARIES AND PS4_EXTRA_LINK_LIBRARIES)
    target_link_libraries(dg_ps4_video_smoke PRIVATE ${PS4_EXTRA_LINK_LIBRARIES})
  endif()
endif()
