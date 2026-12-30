add_library(dg_story STATIC
  src/command_table.cpp
  src/script.cpp
  src/vm.cpp
  src/bundle.cpp
  src/recovered_core_handlers.cpp
  src/recovered_bcs_handlers.cpp
  src/recovered_condition_classes.cpp
  src/recovered_vm.cpp
  src/recovered_bcs_state_handlers.cpp
  src/recovered_cbs_control.cpp
  src/recovered_bcs_presentation_handlers.cpp
)
add_library(dg::story ALIAS dg_story)

target_include_directories(dg_story PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/include")
target_compile_features(dg_story PUBLIC cxx_std_17)

if(TARGET dg_save)
  target_link_libraries(dg_story PUBLIC dg_save)
else()
  # Standalone story build fallback: reuse only the dependency-free JSON DOM.
  target_sources(dg_story PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/../save/src/json.cpp")
  target_include_directories(dg_story PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/../save/include")
endif()

if(TARGET dg_warnings)
  target_link_libraries(dg_story PUBLIC dg_warnings)
else()
  if(MSVC)
    target_compile_options(dg_story PRIVATE /W4 /permissive-)
  else()
    target_compile_options(dg_story PRIVATE -Wall -Wextra -Wpedantic)
  endif()
endif()

if(NOT DG_TARGET_PS4)
  # Host CLI: verifies the packaged runtime bundle/index/splits and runs the VM
  # smoke over all 126 EventScripts. Not part of the PS4 runtime image.
  add_executable(dg_story_bundle_cli tools/story_bundle_cli.cpp)
  target_link_libraries(dg_story_bundle_cli PRIVATE dg_story)
  get_filename_component(_dg_story_repo_root "${CMAKE_CURRENT_SOURCE_DIR}/../.." ABSOLUTE)
  target_compile_definitions(dg_story_bundle_cli PRIVATE
    DG_STORY_SOURCE_DIR="${_dg_story_repo_root}")
endif()
