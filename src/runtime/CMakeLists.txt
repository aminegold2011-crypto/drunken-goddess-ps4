# r21/r25 runtime video service + A/V scheduler integration library.
#
# The library target is named dg_video_runtime because the public executable
# target dg_runtime (below, r11) is the unified host runtime app shell.
add_library(dg_video_runtime STATIC
  sha256.cpp
  video_catalog.cpp
  video_manifest.cpp
  video_service.cpp
  ps4_video_presentation.cpp
  av_runtime.cpp
  av_loop_adapter.cpp
)
add_library(dg::runtime ALIAS dg_video_runtime)

target_include_directories(dg_video_runtime PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_compile_features(dg_video_runtime PUBLIC cxx_std_17)
set_target_properties(dg_video_runtime PROPERTIES CXX_EXTENSIONS OFF)

if(TARGET dg_text)
  set(_dg_video_runtime_text_target dg_text)
elseif(TARGET dg::text)
  set(_dg_video_runtime_text_target dg::text)
else()
  message(FATAL_ERROR "dg_video_runtime requires dg_text (define/add it before add_subdirectory(src/runtime))")
endif()

target_link_libraries(dg_video_runtime
  PUBLIC dg_avsync dg_video dg_render ${_dg_video_runtime_text_target}
)

if(MSVC)
  target_compile_options(dg_video_runtime PRIVATE /W4 /permissive- /utf-8 /Zc:__cplusplus)
else()
  target_compile_options(dg_video_runtime PRIVATE -Wall -Wextra -Wpedantic)
endif()

# ---------------------------------------------------------------------------
# r11 unified host runtime app shell (dg_runtime_app + dg_runtime executable)
# ---------------------------------------------------------------------------
# The app shell links every merged host runtime module. It is built in the
# root project (after gameplay/ui/loc_ui/persistence/settings_ui) and skipped
# in standalone src/runtime builds (tests/runtime only needs dg_video_runtime).
set(_dg_runtime_app_deps
  dg_core
  dg_core_state
  dg_platform
  dgpack
  dg_text
  dg_audio
  dg_input
  dg_save
  dg_render
  dg_ui
  dg_boot_sequence
  dg_loc_ui
  dg_loc_ui_boot
  dg_persistence
  dg_replay
  dg_story
  dg_event_runtime
  dg_bar_runtime
  dg_search_runtime
  dg_perf
)
set(_dg_runtime_app_have_deps TRUE)
foreach(_dg_dep IN LISTS _dg_runtime_app_deps)
  if(NOT TARGET ${_dg_dep})
    set(_dg_runtime_app_have_deps FALSE)
  endif()
endforeach()

if(NOT DG_TARGET_PS4 AND _dg_runtime_app_have_deps)
  add_library(dg_runtime_app STATIC
    app_options.cpp
    input_script.cpp
    app_assets.cpp
    app_audio.cpp
    app_scene.cpp
    app_window.cpp
    runtime_app.cpp
    app_selftest.cpp
  )
  add_library(dg::app ALIAS dg_runtime_app)
  target_include_directories(dg_runtime_app PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/..")
  target_compile_features(dg_runtime_app PUBLIC cxx_std_17)
  set_target_properties(dg_runtime_app PROPERTIES CXX_EXTENSIONS OFF)
  get_filename_component(_dg_runtime_repo_root "${CMAKE_CURRENT_SOURCE_DIR}/../.." ABSOLUTE)
  target_compile_definitions(dg_runtime_app PRIVATE
    DG_RUNTIME_REPO_ROOT="${_dg_runtime_repo_root}"
  )
  target_link_libraries(dg_runtime_app
    PUBLIC ${_dg_runtime_app_deps} dg_video_runtime
    PRIVATE dg_warnings
  )

  add_executable(dg_runtime app_main.cpp)
  target_link_libraries(dg_runtime PRIVATE dg_runtime_app)
  target_compile_features(dg_runtime PRIVATE cxx_std_17)
  set_target_properties(dg_runtime PROPERTIES CXX_EXTENSIONS OFF)
  if(TARGET dg_warnings)
    target_link_libraries(dg_runtime PRIVATE dg_warnings)
  endif()
  install(TARGETS dg_runtime RUNTIME DESTINATION bin)

  # p34 helper (agent-47): host heap-allocation probe. Links the untouched
  # runtime app shell with counting global operator new/delete to measure
  # per-tick allocation churn on the real runtime path. Host-only profiling
  # tool; not part of the PS4 build path.
  add_executable(dg_perf_alloc_probe
    "${CMAKE_CURRENT_SOURCE_DIR}/../perf/p34_alloc_probe_main.cpp")
  target_link_libraries(dg_perf_alloc_probe PRIVATE dg_runtime_app)
  if(WIN32)
    # GetProcessMemoryInfo for host RSS reporting in the probe JSON.
    target_link_libraries(dg_perf_alloc_probe PRIVATE psapi)
  endif()
  target_compile_features(dg_perf_alloc_probe PRIVATE cxx_std_17)
  set_target_properties(dg_perf_alloc_probe PROPERTIES CXX_EXTENSIONS OFF)
  if(TARGET dg_warnings)
    target_link_libraries(dg_perf_alloc_probe PRIVATE dg_warnings)
  endif()
else()
  message(STATUS "dg_runtime_app: skipped (host app shell requires the full root module set)")
endif()
