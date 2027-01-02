cmake_minimum_required(VERSION 3.16)

# s12/p28/p91: PS4 runtime entry facade (host-testable), real-flow state
# telemetry observer (host-testable), replay input adapter, p29 device marker
# checks and concrete PS4 runtime ports. The facade, device markers, state
# observer and replay input are always built; ps4_runtime_ports.cpp is compiled
# only for DG_TARGET_PS4 and pulls the OpenOrbis-backed platform/audio/input/
# video/render/runtime/persistence/asset services together behind RuntimePorts.
set(_dg_ps4_app_sources
  runtime_engine.cpp
  runtime_facade.cpp
  runtime_entry_flow.cpp
  runtime_startup.cpp
  shared_assets.cpp
  crash_handler.cpp
  device_markers.cpp
  replay_runtime_input.cpp
  runtime_state_telemetry.cpp
)
# fix04: on PS4 the direct-memory mmap interposer must be an object of the
# final executable so its strong __mmap/__munmap/__madvise definitions are
# seen before OpenOrbis's libc archive (which otherwise pulls its own
# mmap.lo.o/__mmap and fails with duplicate symbols).
if(NOT DG_TARGET_PS4)
  list(APPEND _dg_ps4_app_sources direct_mmap.cpp)
endif()
add_library(dg_ps4_app STATIC ${_dg_ps4_app_sources})
add_library(dg::ps4_app ALIAS dg_ps4_app)
target_include_directories(dg_ps4_app PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_compile_features(dg_ps4_app PUBLIC cxx_std_17)
set_target_properties(dg_ps4_app PROPERTIES CXX_EXTENSIONS OFF)
# device_markers.cpp wires the canonical device marker formatters plus the
# save round-trip/recovery and console-command checks through the real
# persistence/telemetry modules on host and PS4 targets.
# ReplayRuntimeInput (p27) sits on the d07 input pipeline and the r07 replay
# codec so console replay is host-testable without any PS4 SDK headers.
# RuntimeEngine (p28) composes the recovered wave-5 runtime modules (boot
# slice, UI flow + real-asset overlay renderer, EventScript/story runtime,
# gameplay/search runtime, persistence, assets, audio, input and video); all of
# them are host+PS4 targets and none of them is the host-only dg_runtime_app.
target_link_libraries(dg_ps4_app
  PUBLIC
    dg_core
    dg_input
    dg_replay
    dg_ui
    dg_boot_slice
    dg_gameplay_session
    dg_search_runtime
    dg_event_runtime
    dg_story
    dg_persistence
    dg_audio
    dg_render
    dg_video_runtime
    dgpack
    dg_platform
  PRIVATE dg_warnings
)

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
