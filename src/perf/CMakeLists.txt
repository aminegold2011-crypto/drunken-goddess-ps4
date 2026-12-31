# Performance telemetry harness (task p81).
#
# dg_perf links only dg_core (telemetry) + dg_platform (timers) so both the
# host build and the PS4/OpenOrbis build path can compile it unchanged.
add_library(dg_perf STATIC
  perf_harness.cpp
)
add_library(dg::perf ALIAS dg_perf)
target_include_directories(dg_perf PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/include")
target_link_libraries(dg_perf PUBLIC dg_core dg_platform PRIVATE dg_warnings)
if(WIN32 AND NOT DG_TARGET_PS4)
  # GetProcessMemoryInfo for host RSS/peak working-set sampling.
  target_link_libraries(dg_perf PRIVATE psapi)
endif()

# Host workload driver (render-2d-batch / audio-mix / asset-load / all).
if(NOT DG_TARGET_PS4)
  add_executable(dg_perf_harness perf_harness_main.cpp)
  target_link_libraries(dg_perf_harness
    PRIVATE dg_perf dg_render dg_audio dg_warnings)
  if(WIN32)
    target_link_libraries(dg_perf_harness PRIVATE psapi)
  endif()
  target_compile_definitions(dg_perf_harness PRIVATE
    DG_PERF_REPO_ROOT="${CMAKE_SOURCE_DIR}")
  install(TARGETS dg_perf_harness RUNTIME DESTINATION bin)
else()
  # PS4 build-path link sample: proves the perf harness compiles and links as
  # a real PS4 ELF (OpenOrbis/ld.lld). Run it on console for PERF_* output;
  # console baseline numbers remain PENDING hardware.
  add_executable(dg_perf_ps4_sample ps4_perf_link_sample.cpp)
  target_link_libraries(dg_perf_ps4_sample PRIVATE dg_perf dg_core dg_platform dg_warnings)
  target_compile_features(dg_perf_ps4_sample PRIVATE cxx_std_17)
  set_target_properties(dg_perf_ps4_sample PROPERTIES
    CXX_EXTENSIONS OFF
    POSITION_INDEPENDENT_CODE ON
  )
  if(DEFINED PS4_LINKER_SCRIPT AND PS4_LINKER_SCRIPT)
    target_link_options(dg_perf_ps4_sample PRIVATE "-Wl,-T,${PS4_LINKER_SCRIPT}")
  endif()
  if(DEFINED PS4_EXTRA_LINK_LIBRARIES AND PS4_EXTRA_LINK_LIBRARIES)
    target_link_libraries(dg_perf_ps4_sample PRIVATE ${PS4_EXTRA_LINK_LIBRARIES})
  endif()
endif()
