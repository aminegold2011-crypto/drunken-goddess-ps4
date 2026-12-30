# r03 gameplay data loader + pure deterministic rules tests.
cmake_minimum_required(VERSION 3.16)

if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(dg_gameplay_tests LANGUAGES CXX)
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
  if(NOT TARGET dg_gameplay_data)
    add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../../src/gameplay
                     ${CMAKE_CURRENT_BINARY_DIR}/dg_gameplay_build)
  endif()
endif()

set(DG_R03_FIXTURE
  "${CMAKE_CURRENT_SOURCE_DIR}/../fixtures/gameplay/r03_gameplay_bundle.json")

add_executable(dg_gameplay_json_tests test_json.cpp)
target_include_directories(dg_gameplay_json_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_link_libraries(dg_gameplay_json_tests PRIVATE dg_gameplay_data dg_warnings)

add_executable(dg_gameplay_loader_tests test_loader.cpp)
target_include_directories(dg_gameplay_loader_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_compile_definitions(dg_gameplay_loader_tests PRIVATE
  "DG_R03_FIXTURE_PATH=\"${DG_R03_FIXTURE}\"")
target_link_libraries(dg_gameplay_loader_tests PRIVATE dg_gameplay_data dg_warnings)

add_executable(dg_gameplay_rules_tests test_rules.cpp)
target_include_directories(dg_gameplay_rules_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_compile_definitions(dg_gameplay_rules_tests PRIVATE
  "DG_R03_FIXTURE_PATH=\"${DG_R03_FIXTURE}\"")
target_link_libraries(dg_gameplay_rules_tests PRIVATE dg_gameplay_rules dg_gameplay_data dg_warnings)

# g03 search-mode and collection mechanics tests.
add_executable(dg_search_collection_tests
  test_search_collection.cpp
  test_search_collection_rules.cpp
  test_search_collection_flows.cpp
  test_search_collection_interactions.cpp)
target_include_directories(dg_search_collection_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_link_libraries(dg_search_collection_tests PRIVATE dg_search_collection dg_warnings)

# p06/agent-50 folded native vectors: 17 acquire + 14 eligibility + 7 draw +
# 2 build = 40 vectors from shipping-exe Unicorn execution.
add_executable(dg_search_p06_vectors_tests test_p06_native_vectors.cpp)
target_include_directories(dg_search_p06_vectors_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_compile_definitions(dg_search_p06_vectors_tests PRIVATE
  "DG_P06_AGENT50_VECTORS_PATH=\"${CMAKE_CURRENT_SOURCE_DIR}/../../analysis/gameplay/p06_agent50_conformance_vectors.json\"")
target_link_libraries(dg_search_p06_vectors_tests PRIVATE
  dg_search_collection dg_gameplay_data dg_warnings)

# p16 agent-46 recovered C02/C09 vectors: 44 agent-12 + 45 agent-2
# eligibility, 10 special-drink dedup, 8 seed-init truth rows, 4 UCRT vectors.
add_executable(dg_search_p16_agent46_vectors_tests p16_agent46_c02_c09.cpp)
target_include_directories(dg_search_p16_agent46_vectors_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_compile_definitions(dg_search_p16_agent46_vectors_tests PRIVATE
  "DG_P16_AGENT46_VECTORS_PATH=\"${CMAKE_CURRENT_SOURCE_DIR}/../../analysis/gameplay/p16_agent46_c02_c09_vectors.json\"")
target_link_libraries(dg_search_p16_agent46_vectors_tests PRIVATE
  dg_search_collection dg_gameplay_data dg_warnings)

# r18 search-mode/collection runtime adapter tests (requires dg_save from root).
if(TARGET dg_search_runtime)
  add_executable(dg_search_runtime_tests test_search_runtime.cpp)
  target_include_directories(dg_search_runtime_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/..")
  target_link_libraries(dg_search_runtime_tests PRIVATE dg_search_runtime dg_save dg_warnings)
  if(TARGET dg_persistence)
    target_link_libraries(dg_search_runtime_tests PRIVATE dg_persistence)
    target_compile_definitions(dg_search_runtime_tests PRIVATE DG_R18_HAVE_PERSISTENCE=1)
  endif()
endif()

# g02 scoring, difficulty and result-screen logic tests.
add_executable(dg_scoring_tests
  test_scoring.cpp)
target_include_directories(dg_scoring_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_link_libraries(dg_scoring_tests PRIVATE dg_scoring dg_warnings)

# p16/p07 recovered scoring runtime 408-vector conformance test.
add_executable(dg_scoring_recovered_tests
  test_scoring_recovered_vectors.cpp)
target_include_directories(dg_scoring_recovered_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_compile_definitions(dg_scoring_recovered_tests PRIVATE
  "DG_SCORING_VECTORS_PATH=\"${CMAKE_CURRENT_SOURCE_DIR}/../../analysis/gameplay/scoring_vectors.json\"")
target_link_libraries(dg_scoring_recovered_tests PRIVATE
  dg_scoring
  dg_gameplay_data
  dg_warnings)

# p16 agent-5 independent scoring conformance harness: thin JSONL adapter over
# the public scoring_vector_runner API; differential comparison is performed by
# tools/gameplay/p16_agent5_scoring_conformance.py (new files only).
add_executable(dg_p16_agent5_scoring_conformance
  p16_agent5_scoring_conformance.cpp)
target_include_directories(dg_p16_agent5_scoring_conformance PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_link_libraries(dg_p16_agent5_scoring_conformance PRIVATE
  dg_scoring
  dg_gameplay_data
  dg_warnings)

# r15 main-game session controller tests (b05 evidence tables, state flows,
# bust/game-over/ending branches, deterministic full-round scenario).
if(TARGET dg_gameplay_session)
  add_executable(dg_gameplay_session_tests
    test_main_game_session_evidence.cpp
    test_main_game_session_flow.cpp
    test_main_game_session_results.cpp
    test_main_game_session_scenario.cpp)
  target_include_directories(dg_gameplay_session_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/..")
  target_compile_definitions(dg_gameplay_session_tests PRIVATE
    "DG_R15_STATE_MACHINE_JSON=\"${CMAKE_CURRENT_SOURCE_DIR}/../../analysis/gameplay/state_machine.json\"")
  target_link_libraries(dg_gameplay_session_tests PRIVATE
    dg_gameplay_session
    dg_gameplay_data
    dg_warnings)
endif()

if(NOT DG_TARGET_PS4)
  add_test(NAME gameplay.json COMMAND dg_gameplay_json_tests)
  add_test(NAME gameplay.loader COMMAND dg_gameplay_loader_tests)
  add_test(NAME gameplay.rules COMMAND dg_gameplay_rules_tests)
  add_test(NAME gameplay.search_collection COMMAND dg_search_collection_tests)
  add_test(NAME gameplay.search_p06_vectors COMMAND dg_search_p06_vectors_tests)
  add_test(NAME gameplay.search_p16_agent46_vectors COMMAND dg_search_p16_agent46_vectors_tests)
  if(TARGET dg_search_runtime_tests)
    add_test(NAME gameplay.search_runtime COMMAND dg_search_runtime_tests)
  endif()
  add_test(NAME gameplay.scoring COMMAND dg_scoring_tests)
  add_test(NAME gameplay.scoring_recovered COMMAND dg_scoring_recovered_tests)
  find_package(Python3 COMPONENTS Interpreter QUIET)
  if(Python3_Interpreter_FOUND)
    add_test(NAME gameplay.p16_agent5_scoring_conformance
      COMMAND "${Python3_EXECUTABLE}"
        "${CMAKE_CURRENT_SOURCE_DIR}/../../tools/gameplay/p16_agent5_scoring_conformance.py"
        --harness "$<TARGET_FILE:dg_p16_agent5_scoring_conformance>"
        --extra-vectors "${CMAKE_CURRENT_SOURCE_DIR}/../../analysis/gameplay/p16_agent5_extra_vectors.json"
        --quiet)
  endif()
  if(TARGET dg_gameplay_session_tests)
    add_test(NAME gameplay.session_controller COMMAND dg_gameplay_session_tests)
  endif()
endif()
