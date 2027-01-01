# p20 host full-playthrough composition tests (host only).
add_executable(dg_playthrough_tests
  test_playthrough.cpp
  ${CMAKE_SOURCE_DIR}/tests/test_framework.cpp
  ${CMAKE_SOURCE_DIR}/tests/test_main.cpp
)
target_include_directories(dg_playthrough_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_link_libraries(dg_playthrough_tests PRIVATE
  dg_playthrough_core
  dg_ui
  dg_warnings
)
target_compile_features(dg_playthrough_tests PRIVATE cxx_std_17)
set_target_properties(dg_playthrough_tests PROPERTIES CXX_EXTENSIONS OFF)
target_compile_definitions(dg_playthrough_tests PRIVATE
  DG_PLAYTHROUGH_REPO_ROOT="${CMAKE_CURRENT_SOURCE_DIR}/../.."
)

if(NOT DG_TARGET_PS4)
  add_test(NAME dg_playthrough_tests COMMAND dg_playthrough_tests)
  add_test(NAME dg_playthrough_cli
    COMMAND dg_playthrough
            --repo-root "${CMAKE_CURRENT_SOURCE_DIR}/../.."
            --out "${CMAKE_CURRENT_BINARY_DIR}/cli_out"
            --trace "${CMAKE_CURRENT_BINARY_DIR}/cli_out/trace.jsonl"
            --summary "${CMAKE_CURRENT_BINARY_DIR}/cli_out/summary.json"
  )
  set_tests_properties(dg_playthrough_cli PROPERTIES
    PASS_REGULAR_EXPRESSION "ok=1 records=749 body_records=747 .* final_screen=load"
  )
  # P93-12: malformed --seed values must be rejected (exit 2), not coerced
  # to 0/ULLONG_MAX or partially parsed.
  foreach(bad_seed abc 12x -1 18446744073709551616)
    add_test(NAME "dg_playthrough_cli_bad_seed_${bad_seed}"
      COMMAND dg_playthrough --seed "${bad_seed}")
    set_tests_properties("dg_playthrough_cli_bad_seed_${bad_seed}" PROPERTIES
      WILL_FAIL TRUE
    )
  endforeach()
endif()
