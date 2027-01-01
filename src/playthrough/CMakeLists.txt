cmake_minimum_required(VERSION 3.16)

# p20 host full-playthrough composition: one deterministic dg-parity-trace-v1
# trace from boot_harness + gameplay session + search runtime + UI flow +
# scoring_ui + recovered p73 dg_save GVAS/INI save format.
add_library(dg_playthrough_core STATIC
  playthrough.cpp
)
add_library(dg::playthrough ALIAS dg_playthrough_core)

target_include_directories(dg_playthrough_core PUBLIC
  "${CMAKE_CURRENT_SOURCE_DIR}/.."
  "${CMAKE_CURRENT_SOURCE_DIR}/../.."
)
target_compile_features(dg_playthrough_core PUBLIC cxx_std_17)
set_target_properties(dg_playthrough_core PROPERTIES CXX_EXTENSIONS OFF)

target_link_libraries(dg_playthrough_core
  PUBLIC
    dg_boot_harness
    dg_gameplay_session
    dg_search_runtime
    dg_scoring_ui
    dg_ui
    dg_scoring
    dg_save
  PRIVATE
    dg_warnings
)

add_executable(dg_playthrough playthrough_main.cpp)
target_link_libraries(dg_playthrough PRIVATE dg_playthrough_core dg_warnings)
target_compile_features(dg_playthrough PRIVATE cxx_std_17)
set_target_properties(dg_playthrough PROPERTIES CXX_EXTENSIONS OFF)
