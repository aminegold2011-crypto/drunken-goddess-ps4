# r03 gameplay data loader + pure rules modules.
#
# Both libraries are dependency-free runtime code (no engine/platform calls) so
# they build on host and PS4 alike and can be unit-tested without a GPU.

add_library(dg_gameplay_data STATIC
  data/json.cpp
  data/model.cpp
  data/loader.cpp
)
add_library(dg::gameplay::data ALIAS dg_gameplay_data)
target_include_directories(dg_gameplay_data PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_link_libraries(dg_gameplay_data PUBLIC dg_warnings)

add_library(dg_gameplay_rules STATIC
  rules/rules.cpp
)
add_library(dg::gameplay::rules ALIAS dg_gameplay_rules)
target_include_directories(dg_gameplay_rules PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_link_libraries(dg_gameplay_rules PUBLIC dg_gameplay_data dg_warnings)

# g04 Fam character animation and trick sequence runtime (C++17).
#
# Expects dg_core_state, dg_video, dg_render, dg_avsync and dg_text to be
# defined by the root build (see root CMakeLists.txt ordering). A standalone
# tests/gameplay build only assembles the dependency-free r03 libraries.
if(TARGET dg_core_state AND TARGET dg_video AND TARGET dg_render
   AND TARGET dg_avsync AND TARGET dg_text)
  add_library(dg_fam_runtime STATIC
    fam_manifest.cpp
    fam_runtime.cpp
  )
  add_library(dg::gameplay::fam ALIAS dg_fam_runtime)

  target_include_directories(dg_fam_runtime PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/..")
  target_compile_features(dg_fam_runtime PUBLIC cxx_std_17)
  set_target_properties(dg_fam_runtime PROPERTIES CXX_EXTENSIONS OFF)

  target_link_libraries(dg_fam_runtime
    PUBLIC
      dg_core_state
      dg_video
      dg_render
      dg_avsync
      dg_text
    PRIVATE
      dg_warnings
  )
else()
  message(STATUS "dg_fam_runtime skipped: root runtime dependencies are not all defined")
endif()
