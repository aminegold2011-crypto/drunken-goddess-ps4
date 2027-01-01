cmake_minimum_required(VERSION 3.16)

# p75 host boot/title/menu state-flow harness: deterministic fixed-step driver
# over the committed converted datasets (boot config, layouts, localization,
# r23 settings/pause controllers, r28 persistence, r07 input).
add_library(dg_boot_harness STATIC
  boot_harness.cpp
  scenarios.cpp
  trace_json.cpp
)
add_library(dg::boot_harness ALIAS dg_boot_harness)

target_include_directories(dg_boot_harness PUBLIC
  "${CMAKE_CURRENT_SOURCE_DIR}/.."
)
target_compile_features(dg_boot_harness PUBLIC cxx_std_17)
set_target_properties(dg_boot_harness PROPERTIES CXX_EXTENSIONS OFF)

target_link_libraries(dg_boot_harness
  PUBLIC
    dg_boot_slice
    dg_boot_sequence
    dg_loc_ui_boot
    dg_loc_ui
    dg_settings_ui
    dg_persistence
    dg_input
    dg_ui
    dg_platform
    dgpack
    dg_audio
    dg_text
    dg_save
    dg_core_state
    dg_render
  PRIVATE
    dg_warnings
)

add_executable(dg_boot_harness_cli harness_main.cpp)
target_link_libraries(dg_boot_harness_cli PRIVATE dg_boot_harness)
target_compile_features(dg_boot_harness_cli PRIVATE cxx_std_17)
set_target_properties(dg_boot_harness_cli PROPERTIES CXX_EXTENSIONS OFF)

if(DG_TARGET_PS4)
  # Not a PS4 deliverable; host harness only. Kept buildable for parity with
  # the other host-testable libraries.
else()
  install(TARGETS dg_boot_harness_cli RUNTIME DESTINATION bin)
endif()
