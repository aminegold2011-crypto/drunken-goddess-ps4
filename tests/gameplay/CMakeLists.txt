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
# p15 helper: p05 Q6 WB_GameMenu native flow tests (pure host).
add_executable(dg_game_menu_flow_tests test_game_menu_flow.cpp)
target_include_directories(dg_game_menu_flow_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_link_libraries(dg_game_menu_flow_tests PRIVATE dg_game_menu_flow dg_warnings)

# p15 helper: p05 Q8 native event-script effects tests (pure host).
add_executable(dg_native_script_effects_tests test_native_script_effects.cpp)
target_include_directories(dg_native_script_effects_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_link_libraries(dg_native_script_effects_tests PRIVATE dg_native_script_effects dg_warnings)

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

# p16 agent-17 recovered search catalog slices: 98 p06 oracle vectors covering
# U06 (4), U10 (26), U13 (23), U16 (10), U17 (35) plus catalog/flow checks.
add_executable(dg_search_p16_agent17_tests test_p16_agent17_search_catalog.cpp)
target_include_directories(dg_search_p16_agent17_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_compile_definitions(dg_search_p16_agent17_tests PRIVATE
  "DG_P16_AGENT17_VECTORS_PATH=\"${CMAKE_CURRENT_SOURCE_DIR}/../../analysis/gameplay/p06_search_rules_vectors.json\"")
target_link_libraries(dg_search_p16_agent17_tests PRIVATE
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

# p16/p07 recovered scoring runtime 476-vector conformance test.
add_executable(dg_scoring_recovered_tests
  test_scoring_recovered_vectors.cpp)
target_include_directories(dg_scoring_recovered_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_compile_definitions(dg_scoring_recovered_tests PRIVATE
  "DG_SCORING_VECTORS_PATH=\"${CMAKE_CURRENT_SOURCE_DIR}/../../analysis/gameplay/scoring_vectors.json\"")
target_link_libraries(dg_scoring_recovered_tests PRIVATE
  dg_scoring
  dg_gameplay_data
  dg_warnings)

# p16 agent-47 additive parity tests: legacy scoring facade default paths vs
# the recovered scoring runtime (gameplay/scoring_recovered.{h,cpp}).
add_executable(dg_p16_agent47_scoring_facade_tests
  test_p16_agent47_scoring_facade.cpp)
target_include_directories(dg_p16_agent47_scoring_facade_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_link_libraries(dg_p16_agent47_scoring_facade_tests PRIVATE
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

# p16 agent-32 real-exe FAM conformance harness: checks all 867 Unicorn vectors
# emitted from the original shipping executable against dg_fam_runtime.
if(TARGET dg_fam_runtime)
  add_executable(dg_p16_agent32_fam_conformance
    p16_agent32_fam_conformance.cpp)
  target_include_directories(dg_p16_agent32_fam_conformance PRIVATE
    "${CMAKE_CURRENT_SOURCE_DIR}/.."
    "${CMAKE_CURRENT_SOURCE_DIR}/../../src")
  target_compile_definitions(dg_p16_agent32_fam_conformance PRIVATE
    "DG_P16_AGENT32_FAM_VECTORS_PATH=\"${CMAKE_CURRENT_SOURCE_DIR}/../../analysis/gameplay/p16_agent32_fam_exe_vectors.json\"")
  target_link_libraries(dg_p16_agent32_fam_conformance PRIVATE
    dg_fam_runtime
    dg_warnings)
endif()

# r15 main-game session controller tests (b05 evidence tables, state flows,
# bust/game-over/ending branches, deterministic full-round scenario).
if(TARGET dg_gameplay_session)
  add_executable(dg_gameplay_session_tests
    test_main_game_session_evidence.cpp
    test_main_game_session_flow.cpp
    test_main_game_session_results.cpp
    test_main_game_session_scenario.cpp
    test_story_script_runner.cpp
    test_retry_save_state.cpp)
  target_include_directories(dg_gameplay_session_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/..")
  target_compile_definitions(dg_gameplay_session_tests PRIVATE
    "DG_R15_STATE_MACHINE_JSON=\"${CMAKE_CURRENT_SOURCE_DIR}/../../analysis/gameplay/state_machine.json\""
    "DG_STORY_BUNDLE_PATH=\"${CMAKE_CURRENT_SOURCE_DIR}/../../analysis/gameplay/story_bundle.json\"")
  target_link_libraries(dg_gameplay_session_tests PRIVATE
    dg_gameplay_session
    dg_gameplay_data
    dg_scoring_ui
    dg_warnings)

  # fix12 R2-3: decoded EventScript event bridge over StoryScriptRunner ->
  # EventRouter -> bound runtime services.
  add_executable(dg_story_event_bridge_tests
    test_story_event_bridge.cpp)
  target_include_directories(dg_story_event_bridge_tests PRIVATE
    "${CMAKE_CURRENT_SOURCE_DIR}/..")
  target_compile_definitions(dg_story_event_bridge_tests PRIVATE
    "DG_STORY_BUNDLE_PATH=\"${CMAKE_CURRENT_SOURCE_DIR}/../../analysis/gameplay/story_bundle.json\"")
  target_link_libraries(dg_story_event_bridge_tests PRIVATE
    dg_gameplay_session
    dg_event_runtime
    dg_warnings)

  # fix12 helper agent-20: independent review regression tests for the R2-3
  # decoded event bridge (StartSearchMode Win/EventScene guard vs original
  # SearchMode::Start 0x144e200f0 and merged full-round bridge pins).
  add_executable(dg_fix12_agent20_r23_bridge_tests
    test_fix12_agent20_r23_bridge.cpp)
  target_include_directories(dg_fix12_agent20_r23_bridge_tests PRIVATE
    "${CMAKE_CURRENT_SOURCE_DIR}/..")
  target_compile_definitions(dg_fix12_agent20_r23_bridge_tests PRIVATE
    "DG_STORY_BUNDLE_PATH=\"${CMAKE_CURRENT_SOURCE_DIR}/../../analysis/gameplay/story_bundle.json\"")
  target_link_libraries(dg_fix12_agent20_r23_bridge_tests PRIVATE
    dg_gameplay_session
    dg_event_runtime
    dg_native_script_effects
    dg_warnings)

  # fix12 helper agent-12: decoded result-script bar-board state tests
  # (TiltBoard Reset=false/true state machine per exe 0x144e428b0/0x144e42f40,
  # RemoveAllGlasses 0x144d6d3d0, CS_Battle_Win / CS_EVENT_010_00 / full round).
  add_executable(dg_fix12_agent12_board_state_tests
    test_fix12_agent12_board_state.cpp)
  target_include_directories(dg_fix12_agent12_board_state_tests PRIVATE
    "${CMAKE_CURRENT_SOURCE_DIR}/..")
  target_compile_definitions(dg_fix12_agent12_board_state_tests PRIVATE
    "DG_STORY_BUNDLE_PATH=\"${CMAKE_CURRENT_SOURCE_DIR}/../../analysis/gameplay/story_bundle.json\"")
  target_link_libraries(dg_fix12_agent12_board_state_tests PRIVATE
    dg_gameplay_session
    dg_event_runtime
    dg_warnings)

  # fix12 helper agent-37: decoded growth-widget command wiring tests
  # (ShowGrowthScreen 0x144d86f30 / ShowGrowthScreenLeftOnly +0x2e8
  # 0x144d872c0 / ShowLevelUp 0x144d890b0, fresh WB_GameOver_C per command,
  # ResolveRetryButtonText 0x144e65ec0 precedence, decoded 8/2/3 scripts,
  # full-round + GameOver-state isolation).
  add_executable(dg_fix12_agent37_growth_widget_tests
    test_fix12_agent37_growth_widget.cpp)
  target_include_directories(dg_fix12_agent37_growth_widget_tests PRIVATE
    "${CMAKE_CURRENT_SOURCE_DIR}/..")
  target_compile_definitions(dg_fix12_agent37_growth_widget_tests PRIVATE
    "DG_STORY_BUNDLE_PATH=\"${CMAKE_CURRENT_SOURCE_DIR}/../../analysis/gameplay/story_bundle.json\"")
  target_link_libraries(dg_fix12_agent37_growth_widget_tests PRIVATE
    dg_gameplay_session
    dg_event_runtime
    dg_warnings)
endif()

# p16 agent-12 recovered-Fam session adapter tests (new files only).
if(TARGET dg_gameplay_session AND TARGET dg_fam_runtime)
  add_executable(dg_p16_agent12_fam_session_test
    p16_agent12_fam_session_test.cpp)
  target_include_directories(dg_p16_agent12_fam_session_test PRIVATE
    "${CMAKE_CURRENT_SOURCE_DIR}/..")
  target_link_libraries(dg_p16_agent12_fam_session_test PRIVATE
    dg_gameplay_session
    dg_fam_runtime
    dg_warnings)
endif()

# p16 agent-37 recovered-Fam session follow-up adapter tests (new files only).
if(TARGET dg_gameplay_session AND TARGET dg_fam_runtime)
  add_executable(dg_p16_agent37_fam_session_test
    p16_agent37_fam_session_test.cpp)
  target_include_directories(dg_p16_agent37_fam_session_test PRIVATE
    "${CMAKE_CURRENT_SOURCE_DIR}/..")
  target_link_libraries(dg_p16_agent37_fam_session_test PRIVATE
    dg_gameplay_session
    dg_fam_runtime
    dg_warnings)
endif()

# p87 agent-43 recovered level/round/cost runtime-state module conformance test
# (720 vectors from analysis/gameplay/p87_agent43_level_state_vectors.json).
if(TARGET dg_fam_runtime)
  add_executable(dg_p87_agent43_level_state_tests
    p87_agent43_fam_level_state_test.cpp)
  target_include_directories(dg_p87_agent43_level_state_tests PRIVATE
    "${CMAKE_CURRENT_SOURCE_DIR}/.."
    "${CMAKE_CURRENT_SOURCE_DIR}/../../src")
  target_compile_features(dg_p87_agent43_level_state_tests PRIVATE cxx_std_17)
  target_link_libraries(dg_p87_agent43_level_state_tests PRIVATE
    dg_fam_runtime
    dg_warnings)
endif()

# p16 agent-51 independent search/collection conformance harness (new files
# only). The target auto-enables once the recovered native_* search API exists
# in gameplay/search_collection.h; it is a safe no-op on branches without it.
include(CheckCXXSourceCompiles)
set(_dg_p16_agent51_saved_try_type "${CMAKE_TRY_COMPILE_TARGET_TYPE}")
set(CMAKE_TRY_COMPILE_TARGET_TYPE STATIC_LIBRARY)
set(CMAKE_REQUIRED_INCLUDES "${CMAKE_CURRENT_SOURCE_DIR}/../../src")
check_cxx_source_compiles([[
#include <cstdint>
#include <map>
#include "gameplay/search_collection.h"
int main() {
  using namespace dg::gameplay::search;
  NativeAlcoholRule rule;
  int mx = 0;
  int cur = 0;
  bool skip = false;
  (void)native_required_coin(1, 1.0);
  (void)native_acquire_soul(NativeAcquireInput{});
  (void)native_soul_eligibility(NativeEligibilityObject{}, NativeEligibilityInput{});
  (void)native_draw_search_assignments(NativeDrawInput{});
  (void)native_build_search_assignments(NativeDrawInput{},
                                        std::map<std::uint64_t, std::uint64_t>{});
  (void)native_on_update_alcohol(rule, mx, cur);
  (void)native_reduce_search_count(cur, skip);
  (void)native_clear_search_count(cur);
  (void)native_can_resume_from_save(true, 7, true);
  return 0;
}
]] DG_P16_AGENT51_HAVE_NATIVE_SEARCH_API)
if("${_dg_p16_agent51_saved_try_type}" STREQUAL "")
  unset(CMAKE_TRY_COMPILE_TARGET_TYPE)
else()
  set(CMAKE_TRY_COMPILE_TARGET_TYPE "${_dg_p16_agent51_saved_try_type}")
endif()
unset(CMAKE_REQUIRED_INCLUDES)
unset(_dg_p16_agent51_saved_try_type)
if(DG_P16_AGENT51_HAVE_NATIVE_SEARCH_API AND TARGET dg_search_collection)
  add_executable(dg_p16_agent51_search_conformance
    p16_agent51_search_conformance.cpp)
  target_include_directories(dg_p16_agent51_search_conformance PRIVATE
    "${CMAKE_CURRENT_SOURCE_DIR}/..")
  target_link_libraries(dg_p16_agent51_search_conformance PRIVATE
    dg_search_collection dg_gameplay_data dg_warnings)
endif()

# p16 agent-29 real-exe search conformance JSONL adapter (new files only).
# Guarded by the same native_* API probe; safe no-op on branches without it.
if(DG_P16_AGENT51_HAVE_NATIVE_SEARCH_API AND TARGET dg_search_collection)
  add_executable(dg_p16_agent29_search_exe_conformance
    p16_agent29_search_exe_conformance.cpp)
  target_include_directories(dg_p16_agent29_search_exe_conformance PRIVATE
    "${CMAKE_CURRENT_SOURCE_DIR}/..")
  target_link_libraries(dg_p16_agent29_search_exe_conformance PRIVATE
    dg_search_collection dg_gameplay_data dg_warnings)

  # p16 agent-53 standalone test + JSONL adapter for the 15 agent-29
  # CountUnlockedSpecialDrinks 0x144dcdac0 real-exe vectors via the recovered
  # native_count_unique_special_drinks API (new p16_agent53_* files only).
  add_executable(dg_p16_agent53_count_drinks_tests
    p16_agent53_count_drinks_tests.cpp)
  target_include_directories(dg_p16_agent53_count_drinks_tests PRIVATE
    "${CMAKE_CURRENT_SOURCE_DIR}/..")
  target_compile_definitions(dg_p16_agent53_count_drinks_tests PRIVATE
    "DG_P16_AGENT53_VECTORS_PATH=\"${CMAKE_CURRENT_SOURCE_DIR}/../../analysis/rev/p16_agent29_search_vectors.json\"")
  target_link_libraries(dg_p16_agent53_count_drinks_tests PRIVATE
    dg_search_collection dg_gameplay_data dg_warnings)

  add_executable(dg_p16_agent53_count_drinks_conformance
    p16_agent53_count_drinks_conformance.cpp)
  target_include_directories(dg_p16_agent53_count_drinks_conformance PRIVATE
    "${CMAKE_CURRENT_SOURCE_DIR}/..")
  target_link_libraries(dg_p16_agent53_count_drinks_conformance PRIVATE
    dg_search_collection dg_gameplay_data dg_warnings)
endif()

# p16 agent-2 recovered native search placement bridge tests (B02 catalog
# placement over native_draw_search_assignments; new files only).
add_executable(dg_search_p16_agent2_placement_tests test_p16_agent2_native_placement.cpp)
target_include_directories(dg_search_p16_agent2_placement_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_link_libraries(dg_search_p16_agent2_placement_tests PRIVATE
  dg_search_native_placement dg_search_collection dg_warnings)

# p16 agent-39 recovered level-data defaults + interact enum spot mapping
# (new files only; links the additive dg_search_p16_agent39 library).
if(TARGET dg_search_p16_agent39)
  add_executable(dg_p16_agent39_level_data_tests
    p16_agent39_level_data_tests.cpp)
  target_include_directories(dg_p16_agent39_level_data_tests PRIVATE
    "${CMAKE_CURRENT_SOURCE_DIR}/..")
  target_link_libraries(dg_p16_agent39_level_data_tests PRIVATE
    dg_search_p16_agent39 dg_search_collection dg_warnings)
endif()

# p16 owner integration: recovered enum spot map + cooked level draw data
# applied to the native placement bridge (owner files only).
if(TARGET dg_search_native_placement AND TARGET dg_search_p16_agent39)
  add_executable(dg_p16_owner_recovered_placement_integration
    test_p16_owner_recovered_placement_integration.cpp)
  target_include_directories(dg_p16_owner_recovered_placement_integration PRIVATE
    "${CMAKE_CURRENT_SOURCE_DIR}/..")
  target_link_libraries(dg_p16_owner_recovered_placement_integration PRIVATE
    dg_search_native_placement dg_search_collection dg_search_p16_agent39
    dg_warnings)
endif()

# p16 agent-28 search_runtime soul-assignment rebind parity tests (additive
# file only; links the rebinding runtime + recovered native placement bridge).
if(TARGET dg_search_runtime)
  add_executable(dg_search_p16_agent28_rebind_tests
    test_p16_agent28_search_runtime_rebind.cpp)
  target_include_directories(dg_search_p16_agent28_rebind_tests PRIVATE
    "${CMAKE_CURRENT_SOURCE_DIR}/..")
  target_link_libraries(dg_search_p16_agent28_rebind_tests PRIVATE
    dg_search_runtime dg_search_native_placement dg_save dg_warnings)
endif()

if(NOT DG_TARGET_PS4)
  add_test(NAME gameplay.json COMMAND dg_gameplay_json_tests)
  add_test(NAME gameplay.loader COMMAND dg_gameplay_loader_tests)
  add_test(NAME gameplay.rules COMMAND dg_gameplay_rules_tests)
  add_test(NAME gameplay.menu_flow COMMAND dg_game_menu_flow_tests)
  add_test(NAME gameplay.native_script_effects COMMAND dg_native_script_effects_tests)
  add_test(NAME gameplay.search_collection COMMAND dg_search_collection_tests)
  add_test(NAME gameplay.search_p06_vectors COMMAND dg_search_p06_vectors_tests)
  add_test(NAME gameplay.search_p16_agent46_vectors COMMAND dg_search_p16_agent46_vectors_tests)
  add_test(NAME gameplay.p16_agent17_search_catalog COMMAND dg_search_p16_agent17_tests)
  if(TARGET dg_p16_agent53_count_drinks_tests)
    add_test(NAME gameplay.p16_agent53_count_drinks_tests
      COMMAND dg_p16_agent53_count_drinks_tests)
  endif()
  if(TARGET dg_search_p16_agent2_placement_tests)
    add_test(NAME gameplay.search_p16_agent2_placement COMMAND dg_search_p16_agent2_placement_tests)
  endif()
  if(TARGET dg_p16_agent39_level_data_tests)
    add_test(NAME gameplay.p16_agent39_level_data_tests
      COMMAND dg_p16_agent39_level_data_tests)
  endif()
  if(TARGET dg_p16_owner_recovered_placement_integration)
    add_test(NAME gameplay.p16_owner_recovered_placement_integration
      COMMAND dg_p16_owner_recovered_placement_integration)
  endif()
  if(TARGET dg_search_runtime_tests)
    add_test(NAME gameplay.search_runtime COMMAND dg_search_runtime_tests)
  endif()
  if(TARGET dg_search_p16_agent28_rebind_tests)
    add_test(NAME gameplay.search_p16_agent28_rebind
      COMMAND dg_search_p16_agent28_rebind_tests)
  endif()
  add_test(NAME gameplay.scoring COMMAND dg_scoring_tests)
  add_test(NAME gameplay.scoring_recovered COMMAND dg_scoring_recovered_tests)
  add_test(NAME gameplay.p16_agent47_scoring_facade
    COMMAND dg_p16_agent47_scoring_facade_tests)
  find_package(Python3 COMPONENTS Interpreter QUIET)
  if(Python3_Interpreter_FOUND)
    add_test(NAME gameplay.p16_agent5_scoring_conformance
      COMMAND "${Python3_EXECUTABLE}"
        "${CMAKE_CURRENT_SOURCE_DIR}/../../tools/gameplay/p16_agent5_scoring_conformance.py"
        --harness "$<TARGET_FILE:dg_p16_agent5_scoring_conformance>"
        --extra-vectors "${CMAKE_CURRENT_SOURCE_DIR}/../../analysis/gameplay/p16_agent5_extra_vectors.json"
        --quiet)
    if(TARGET dg_p16_agent51_search_conformance)
      add_test(NAME gameplay.p16_agent51_search_conformance
        COMMAND "${Python3_EXECUTABLE}"
          "${CMAKE_CURRENT_SOURCE_DIR}/../../tools/gameplay/p16_agent51_search_conformance.py"
          --harness "$<TARGET_FILE:dg_p16_agent51_search_conformance>"
          --extra-vectors "${CMAKE_CURRENT_SOURCE_DIR}/../../analysis/gameplay/p16_agent51_extra_vectors.json"
          --quiet)
    endif()
    if(TARGET dg_p16_agent29_search_exe_conformance)
      add_test(NAME gameplay.p16_agent29_search_exe_conformance
        COMMAND "${Python3_EXECUTABLE}"
          "${CMAKE_CURRENT_SOURCE_DIR}/../../tools/gameplay/p16_agent29_search_conformance.py"
          --harness "$<TARGET_FILE:dg_p16_agent29_search_exe_conformance>"
          --allow-known-open)
    endif()
    if(TARGET dg_p16_agent53_count_drinks_conformance)
      add_test(NAME gameplay.p16_agent53_count_drinks_conformance
        COMMAND "${Python3_EXECUTABLE}"
          "${CMAKE_CURRENT_SOURCE_DIR}/../../tools/gameplay/p16_agent53_count_drinks_conformance.py"
          --harness "$<TARGET_FILE:dg_p16_agent53_count_drinks_conformance>")
    endif()
    add_test(NAME gameplay.p16_agent45_signed_number
      COMMAND "${Python3_EXECUTABLE}" -m unittest
        tests.gameplay.test_p16_agent45_signed_number
      WORKING_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/../..")
    set_tests_properties(gameplay.p16_agent45_signed_number PROPERTIES
      ENVIRONMENT "PYTHONUTF8=1")
    add_test(NAME gameplay.p16_agent20_p89_search_trace
      COMMAND "${Python3_EXECUTABLE}" -m unittest
        tests.gameplay.test_p16_agent20_p89_search_trace
      WORKING_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/../..")
    set_tests_properties(gameplay.p16_agent20_p89_search_trace PROPERTIES
      ENVIRONMENT "PYTHONUTF8=1")
    add_test(NAME parity.fix12_agent43_cpp_exe_scoring_conformance
      COMMAND "${Python3_EXECUTABLE}" -m unittest
        tests.parity.test_fix12_agent43_cpp_exe_scoring_conformance
      WORKING_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/../..")
    set_tests_properties(parity.fix12_agent43_cpp_exe_scoring_conformance PROPERTIES
      ENVIRONMENT "PYTHONUTF8=1")
    if(TARGET dg_p16_agent5_scoring_conformance)
      add_test(NAME parity.fix12_agent43_cpp_exe_scoring_e2e
        COMMAND "${Python3_EXECUTABLE}"
          "${CMAKE_CURRENT_SOURCE_DIR}/../../tools/parity/fix12_agent43_cpp_exe_scoring_conformance.py"
          --probe-results "${CMAKE_CURRENT_SOURCE_DIR}/../../reports/evidence/fix12/agent43/cpp_probe43_results.json"
          --harness "$<TARGET_FILE:dg_p16_agent5_scoring_conformance>"
          --out "${CMAKE_CURRENT_BINARY_DIR}/fix12_agent43_cpp_exe_e2e.json")
      set_tests_properties(parity.fix12_agent43_cpp_exe_scoring_e2e PROPERTIES
        ENVIRONMENT "PYTHONUTF8=1")
    endif()
  endif()
  if(TARGET dg_p16_agent32_fam_conformance)
    add_test(NAME gameplay.p16_agent32_fam_exe_conformance
      COMMAND dg_p16_agent32_fam_conformance)
  endif()
  if(TARGET dg_gameplay_session_tests)
    add_test(NAME gameplay.session_controller COMMAND dg_gameplay_session_tests)
  endif()
  if(TARGET dg_story_event_bridge_tests)
    add_test(NAME gameplay.story_event_bridge
      COMMAND dg_story_event_bridge_tests)
  endif()
  if(TARGET dg_fix12_agent20_r23_bridge_tests)
    add_test(NAME gameplay.fix12_agent20_r23_bridge
      COMMAND dg_fix12_agent20_r23_bridge_tests)
  endif()
  if(TARGET dg_fix12_agent12_board_state_tests)
    add_test(NAME gameplay.fix12_agent12_board_state
      COMMAND dg_fix12_agent12_board_state_tests)
  endif()
  if(TARGET dg_fix12_agent37_growth_widget_tests)
    add_test(NAME gameplay.fix12_agent37_growth_widget
      COMMAND dg_fix12_agent37_growth_widget_tests)
  endif()
  if(TARGET dg_p16_agent12_fam_session_test)
    add_test(NAME gameplay.p16_agent12_fam_session
      COMMAND dg_p16_agent12_fam_session_test)
  endif()
  if(TARGET dg_p16_agent37_fam_session_test)
    add_test(NAME gameplay.p16_agent37_fam_session
      COMMAND dg_p16_agent37_fam_session_test)
  endif()
  if(TARGET dg_p87_agent43_level_state_tests)
    add_test(NAME gameplay.p87_agent43_level_state_tests
      COMMAND dg_p87_agent43_level_state_tests
        "${CMAKE_CURRENT_SOURCE_DIR}/../../analysis/gameplay/p87_agent43_level_state_vectors.json")
  endif()
endif()
