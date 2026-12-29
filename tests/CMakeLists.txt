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

if(NOT DG_TARGET_PS4)
  add_executable(dg_story_tests
    test_main.cpp
    test_framework.cpp
    test_story.cpp
  )
  target_include_directories(dg_story_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}")
  target_link_libraries(dg_story_tests PRIVATE dg_story dg_warnings)
  target_compile_definitions(dg_story_tests PRIVATE DG_STORY_SOURCE_DIR="${CMAKE_SOURCE_DIR}")

  set(DG_STORY_TEST_CASES
    story.script_library_parses_decoded_library
    story.control_flow_if_switch
    story.random_weighted_and_uniform_deterministic
    story.run_script_nested_and_missing
    story.jump_and_label
    story.waits_timer_and_advance
    story.choice_and_result_index
    story.wait_event_external
    story.conditions_core_and_chobi
    story.command_events_and_generic_dispatch
    story.all_decoded_classes_dispatch_coverage
    story.decoded_library_smoke_executes_all_scripts
    story.determinism_same_seed
  )
  foreach(dg_story_case IN LISTS DG_STORY_TEST_CASES)
    add_test(NAME ${dg_story_case} COMMAND dg_story_tests "--filter=${dg_story_case}")
  endforeach()
  add_test(NAME dg_story_tests.all COMMAND dg_story_tests)
endif()
