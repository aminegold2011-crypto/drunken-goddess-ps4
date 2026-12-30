# p75 host boot/title/menu state-flow harness tests (host only).
add_executable(dg_boot_harness_tests
  test_boot_harness.cpp
  ${CMAKE_SOURCE_DIR}/tests/test_framework.cpp
  ${CMAKE_SOURCE_DIR}/tests/test_main.cpp
)
target_include_directories(dg_boot_harness_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_link_libraries(dg_boot_harness_tests PRIVATE dg_boot_harness dg_warnings)
target_compile_features(dg_boot_harness_tests PRIVATE cxx_std_17)
set_target_properties(dg_boot_harness_tests PROPERTIES CXX_EXTENSIONS OFF)
target_compile_definitions(dg_boot_harness_tests PRIVATE
  DG_BOOT_HARNESS_REPO_ROOT="${CMAKE_CURRENT_SOURCE_DIR}/../.."
)

set(DG_BOOT_HARNESS_GOLDEN_DIR "${CMAKE_CURRENT_SOURCE_DIR}/golden")

if(NOT DG_TARGET_PS4)
  add_test(NAME dg_boot_harness_tests COMMAND dg_boot_harness_tests)

  foreach(_dg_harness_scenario first_run replay_boot_flow returning_player)
    add_test(
      NAME boot_harness_cli_${_dg_harness_scenario}_golden
      COMMAND dg_boot_harness_cli
              --repo-root "${CMAKE_CURRENT_SOURCE_DIR}/../.."
              --output-dir "${CMAKE_CURRENT_BINARY_DIR}/cli_${_dg_harness_scenario}"
              --scenario ${_dg_harness_scenario}
              --fresh
              --golden-verify "${DG_BOOT_HARNESS_GOLDEN_DIR}/${_dg_harness_scenario}.txt"
    )
    set_tests_properties(boot_harness_cli_${_dg_harness_scenario}_golden PROPERTIES
      PASS_REGULAR_EXPRESSION "golden_verified=[0-9]+ keys"
    )
  endforeach()
endif()
