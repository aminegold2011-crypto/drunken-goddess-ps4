# r14 EventScript runtime integration: condition providers, event router and
# ScriptVm adapter (dependency-free C++17; host + PS4).
add_library(dg_event_runtime STATIC
  src/condition_providers.cpp
  src/event_router.cpp
  src/recovered_condition_model.cpp
  src/runtime_adapter.cpp
  src/trace_harness.cpp
)
add_library(dg::event_runtime ALIAS dg_event_runtime)

target_include_directories(dg_event_runtime PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/include")
target_compile_features(dg_event_runtime PUBLIC cxx_std_17)
set_target_properties(dg_event_runtime PROPERTIES CXX_EXTENSIONS OFF)

target_link_libraries(dg_event_runtime
  PUBLIC
    dg_story
    dg_save
    dg_gameplay_data
    dg_gameplay_rules
    dg_search_collection
    dg_scoring
  PRIVATE
    dg_warnings
)

if(TARGET dg_bar_rules)
  target_link_libraries(dg_event_runtime PUBLIC dg_bar_rules)
  target_compile_definitions(dg_event_runtime PUBLIC DG_EVENT_RUNTIME_HAVE_BAR_RULES=1)
endif()

if(TARGET dg_fam_runtime)
  target_link_libraries(dg_event_runtime PUBLIC dg_fam_runtime)
  target_compile_definitions(dg_event_runtime PUBLIC DG_EVENT_RUNTIME_HAVE_FAM_RUNTIME=1)
endif()

if(NOT DG_TARGET_PS4)
  # Host CLI: runs all decoded EventScripts through ScriptVm + RuntimeAdapter
  # and writes a deterministic JSONL trace (task p70). Not part of the PS4
  # runtime image.
  add_executable(dg_eventscript_harness tools/eventscript_harness_cli.cpp)
  target_link_libraries(dg_eventscript_harness PRIVATE dg_event_runtime)
  get_filename_component(_dg_event_runtime_repo_root
                         "${CMAKE_CURRENT_SOURCE_DIR}/../.." ABSOLUTE)
  target_compile_definitions(dg_eventscript_harness PRIVATE
    DG_EVENT_RUNTIME_SOURCE_DIR="${_dg_event_runtime_repo_root}")
endif()
