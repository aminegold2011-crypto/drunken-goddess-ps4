# r14 condition provider, event router and ScriptVm adapter tests (C++17).
cmake_minimum_required(VERSION 3.16)

if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(dg_event_runtime_tests LANGUAGES CXX)
  set(CMAKE_CXX_STANDARD 17)
  set(CMAKE_CXX_STANDARD_REQUIRED ON)
  set(CMAKE_CXX_EXTENSIONS OFF)
  enable_testing()
  add_library(dg_warnings INTERFACE)
  target_compile_options(dg_warnings INTERFACE
    "$<$<CXX_COMPILER_FRONTEND_VARIANT:MSVC>:/W4>"
    "$<$<NOT:$<CXX_COMPILER_FRONTEND_VARIANT:MSVC>>:-Wall>"
    "$<$<NOT:$<CXX_COMPILER_FRONTEND_VARIANT:MSVC>>:-Wextra>"
    "$<$<NOT:$<CXX_COMPILER_FRONTEND_VARIANT:MSVC>>:-Wpedantic>"
  )
  if(NOT TARGET dg_event_runtime)
    add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../../src/save
                     ${CMAKE_CURRENT_BINARY_DIR}/dg_save_build)
    add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../../src/story
                     ${CMAKE_CURRENT_BINARY_DIR}/dg_story_build)
    add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../../src/gameplay
                     ${CMAKE_CURRENT_BINARY_DIR}/dg_gameplay_build)
    add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../../src/event_runtime
                     ${CMAKE_CURRENT_BINARY_DIR}/dg_event_runtime_build)
  endif()
endif()

get_filename_component(DG_EVENT_RUNTIME_REPO_ROOT
                       "${CMAKE_CURRENT_SOURCE_DIR}/../.." ABSOLUTE)

add_executable(dg_event_runtime_tests
  ../test_main.cpp
  ../test_framework.cpp
  test_event_conditions.cpp
  test_event_router.cpp
  test_event_runtime_vm.cpp
  test_event_host_harness.cpp
  test_recovered_core_handlers.cpp
  test_recovered_bcs_handlers.cpp
  test_recovered_cbs_control.cpp
  test_p17_agent29_vectors.cpp
  test_recovered_vm_agent29.cpp
  test_p17_agent24_bp.cpp
  test_p17_agent38_conformance.cpp
)
target_include_directories(dg_event_runtime_tests PRIVATE
  "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_link_libraries(dg_event_runtime_tests PRIVATE dg_event_runtime dg_warnings)
target_compile_definitions(dg_event_runtime_tests PRIVATE
  "DG_EVENT_RUNTIME_SOURCE_DIR=\"${DG_EVENT_RUNTIME_REPO_ROOT}\"")

add_test(NAME event_runtime.conditions
         COMMAND dg_event_runtime_tests "--filter=event_conditions")
add_test(NAME event_runtime.router
         COMMAND dg_event_runtime_tests "--filter=event_router")
add_test(NAME event_runtime.vm
         COMMAND dg_event_runtime_tests "--filter=event_vm")
# p70 host EventScript trace harness tests over all 173 command classes and
# the 126-script JSONL trace, plus CLI smoke/full runs.
add_test(NAME event_runtime.harness
         COMMAND dg_event_runtime_tests "--filter=event_harness")
# p17 helper agent-27 recovered core command handlers (BP 4-class, RunScript,
# Jump, Random, Case/Weight, Wait) and 126-script corpus regression.
add_test(NAME event_runtime.recovered_core
         COMMAND dg_event_runtime_tests "--filter=event_recovered_core")
# p17 helper agent-29 standalone recovered VM oracle + public-API vector suite.
add_test(NAME event_runtime.recovered_vm_agent29
         COMMAND dg_event_runtime_tests "--filter=event_recovered_vm_agent29")
add_test(NAME event_runtime.p17_agent29_vectors
         COMMAND dg_event_runtime_tests "--filter=event_p17_agent29_vectors")
add_test(NAME event_runtime.p17_agent24_bp
         COMMAND dg_event_runtime_tests "--filter=event_p17_agent24_bp")
# p17 helper agent-38 public-API conformance/golden regression suite.
add_test(NAME event_runtime.p17_agent38
         COMMAND dg_event_runtime_tests "--filter=event_p17_agent38")
if(TARGET dg_eventscript_harness)
  add_test(NAME event_runtime.harness_cli_smoke
           COMMAND dg_eventscript_harness --script CS_Battle_Win)
  add_test(NAME event_runtime.harness_cli_full
           COMMAND dg_eventscript_harness
                   --out "${CMAKE_CURRENT_BINARY_DIR}/eventscript_trace.jsonl")
endif()
add_test(NAME event_runtime.recovered_cbs_control
         COMMAND dg_event_runtime_tests "--filter=event_cbs_recovered")
add_test(NAME dg_event_runtime_tests.all COMMAND dg_event_runtime_tests)

# p17 (agent-36) recovered BCS_ChobiCommand_* state-handler vectors + catalog.
add_executable(dg_event_bcs_state_tests
  ../test_main.cpp
  ../test_framework.cpp
  test_p17_agent36_bcs_state_handlers.cpp
)
target_include_directories(dg_event_bcs_state_tests PRIVATE
  "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_link_libraries(dg_event_bcs_state_tests PRIVATE dg_story dg_warnings)
target_compile_definitions(dg_event_bcs_state_tests PRIVATE
  "DG_EVENT_RUNTIME_SOURCE_DIR=\"${DG_EVENT_RUNTIME_REPO_ROOT}\"")
add_test(NAME event_bcs_state.recovered
         COMMAND dg_event_bcs_state_tests "--filter=p17_agent36")
add_test(NAME event_bcs_state.all COMMAND dg_event_bcs_state_tests)

# p17 (agent-18 helper) recovered glass/board BCS_ChobiCommand_* handler vectors
# + exe manifest (9 handlers: AddGlass, ArrangeGlassesSymmetric, BreakAllGlasses,
# CountUpFamAlcoholMax, HideBoard, RemoveAllGlasses, SetGlassLabel, ShowBoard,
# ShowBoardPlayerAlcoholMaxPreview).
add_executable(dg_event_glass_board_tests
  ../test_main.cpp
  ../test_framework.cpp
  test_p17_agent18_glass_board_handlers.cpp
)
target_include_directories(dg_event_glass_board_tests PRIVATE
  "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_link_libraries(dg_event_glass_board_tests PRIVATE dg_story dg_warnings)
target_compile_definitions(dg_event_glass_board_tests PRIVATE
  "DG_EVENT_RUNTIME_SOURCE_DIR=\"${DG_EVENT_RUNTIME_REPO_ROOT}\"")
add_test(NAME event_glass_board.recovered
         COMMAND dg_event_glass_board_tests "--filter=p17_agent18")
add_test(NAME event_glass_board.all COMMAND dg_event_glass_board_tests)
