add_executable(dg_tests
  test_main.cpp
  test_framework.cpp
  test_version.cpp
  test_log.cpp
  test_cli.cpp
  test_selftest.cpp
)
target_link_libraries(dg_tests PRIVATE dg_core dg_warnings)
target_include_directories(dg_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}")

if(NOT DG_TARGET_PS4)
  # One CTest entry per test case, plus an aggregate run.
  set(DG_TEST_CASES
    version.format_and_parse
    version.build_metadata
    log.level_names_and_parsing
    log.timestamp_and_record_format
    log.logger_filtering_and_sinks
    log.stream_sink
    log.default_logger_roundtrip
    cli.defaults
    cli.actions
    cli.log_options
    cli.errors_and_passthrough
    cli.usage_text
    selftest.builtin_checks_pass
  )
  foreach(dg_case IN LISTS DG_TEST_CASES)
    add_test(NAME ${dg_case} COMMAND dg_tests "--filter=${dg_case}")
  endforeach()
  add_test(NAME dg_tests.all COMMAND dg_tests)

  # End-to-end checks against the real executable.
  add_test(NAME executable.version COMMAND drunken_goddess --version)
  set_tests_properties(executable.version PROPERTIES
    PASS_REGULAR_EXPRESSION "drunken_goddess ${PROJECT_VERSION}")

  add_test(NAME executable.help COMMAND drunken_goddess --help)
  set_tests_properties(executable.help PROPERTIES
    PASS_REGULAR_EXPRESSION "--self-test")

  add_test(NAME executable.self_test COMMAND drunken_goddess --self-test)
  set_tests_properties(executable.self_test PROPERTIES
    PASS_REGULAR_EXPRESSION "self-test passed")

  add_test(NAME executable.default_run COMMAND drunken_goddess)
  set_tests_properties(executable.default_run PROPERTIES
    PASS_REGULAR_EXPRESSION "startup complete")

  add_test(NAME executable.unknown_option COMMAND drunken_goddess --definitely-not-an-option)
  set_tests_properties(executable.unknown_option PROPERTIES WILL_FAIL TRUE)
endif()

add_executable(dg_core_state_tests test_state_machine.cpp)
target_include_directories(dg_core_state_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}")
target_link_libraries(dg_core_state_tests PRIVATE dg_core_state dg_warnings)
if(NOT DG_TARGET_PS4)
  add_test(NAME dg_core_state_tests COMMAND dg_core_state_tests)
endif()

add_executable(dg_boot_sequence_tests test_boot_sequence.cpp)
target_include_directories(dg_boot_sequence_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}")
target_link_libraries(dg_boot_sequence_tests PRIVATE dg_boot_sequence dg_warnings)
if(NOT DG_TARGET_PS4)
  add_test(NAME dg_boot_sequence_tests COMMAND dg_boot_sequence_tests)
endif()
