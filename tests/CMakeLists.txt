add_executable(dg_tests
  test_main.cpp
  test_framework.cpp
  test_version.cpp
  test_log.cpp
  test_cli.cpp
  test_selftest.cpp
  test_telemetry.cpp
  test_app_telemetry.cpp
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
    cli.telemetry_options
    cli.errors_and_passthrough
    cli.usage_text
    selftest.builtin_checks_pass
    telemetry.milestone_names_and_budgets
    telemetry.milestone_clock_and_format
    telemetry.milestone_delta_matches_t_ms
    telemetry.frame_stats_and_percentiles
    telemetry.memory_counters_and_peaks
    telemetry.ring_buffer_rollover
    telemetry.log_file_crash_safe
    telemetry.logger_hook_and_echo
    telemetry.thread_safety
    telemetry.fatal_handler_and_flush
    telemetry.default_path_and_summary
    app_telemetry.initialize_attaches_logger_and_echo
    app_telemetry.disabled_is_noop
    app_telemetry.fatal_handler_conflict_and_crash_record
    app_telemetry.frame_memory_and_log_forwarders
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
    PASS_REGULAR_EXPRESSION "startup complete"
    ENVIRONMENT "DG_CACHE_DIR=${CMAKE_CURRENT_BINARY_DIR}/test-cache-default")

  add_test(NAME executable.unknown_option COMMAND drunken_goddess --definitely-not-an-option)
  set_tests_properties(executable.unknown_option PROPERTIES WILL_FAIL TRUE)

  add_test(NAME executable.telemetry_demo COMMAND dg_telemetry_demo)
  set_tests_properties(executable.telemetry_demo PROPERTIES
    PASS_REGULAR_EXPRESSION "MILESTONE name=startup_complete")

  add_test(NAME executable.telemetry_verify
    COMMAND ${CMAKE_COMMAND}
      "-DDEMO_EXE=$<TARGET_FILE:dg_telemetry_demo>"
      "-DAPP_EXE=$<TARGET_FILE:drunken_goddess>"
      "-DWORK_DIR=${CMAKE_CURRENT_BINARY_DIR}/telemetry-verify"
      -P "${CMAKE_CURRENT_SOURCE_DIR}/verify_telemetry.cmake")

  # Smoke test for the d08 deterministic headless loop CLI (boot/state runtime).
  add_test(NAME headless_loop.smoke COMMAND dg_headless_loop --ticks 8)
  set_tests_properties(headless_loop.smoke PROPERTIES
    PASS_REGULAR_EXPRESSION "result ticks_run=8 "
    ENVIRONMENT "DG_CACHE_DIR=${CMAKE_CURRENT_BINARY_DIR}/test-cache-headless-smoke"
    TIMEOUT 60)

  # End-to-end s13 telemetry/fatal verification for the headless app run.
  find_package(Python3 COMPONENTS Interpreter QUIET)
  add_test(NAME executable.headless_telemetry_verify
    COMMAND ${CMAKE_COMMAND}
      "-DHEADLESS_EXE=$<TARGET_FILE:dg_headless_loop>"
      "-DWORK_DIR=${CMAKE_CURRENT_BINARY_DIR}/headless-telemetry-verify"
      "-DPYTHON_EXE=${Python3_EXECUTABLE}"
      "-DTELEMETRY_CHECK=${CMAKE_SOURCE_DIR}/scripts/ps4/device/telemetry_check.py"
      -P "${CMAKE_CURRENT_SOURCE_DIR}/verify_headless_telemetry.cmake")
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
    story.typed_command_catalog_and_descriptor_table
    story.typed_commands_synthetic_per_class
    story.typed_commands_replay_decoded_exports_per_class
    story.typed_command_waits_unknown_generic_and_real_wait_export
    story.decoded_library_smoke_executes_all_scripts
    story.determinism_same_seed
    story.bundle_verifies_packaged_scripts
    story.bundle_rejects_missing_and_malformed_scripts
  )
  foreach(dg_story_case IN LISTS DG_STORY_TEST_CASES)
    add_test(NAME ${dg_story_case} COMMAND dg_story_tests "--filter=${dg_story_case}")
  endforeach()

  # Host CLI smoke/verifier for the packaged runtime bundle (task x06).
  if(TARGET dg_story_bundle_cli)
    add_test(NAME story_bundle_cli.default COMMAND dg_story_bundle_cli)
    add_test(NAME story_bundle_cli.json COMMAND dg_story_bundle_cli --json)
    set_tests_properties(story_bundle_cli.json PROPERTIES
      PASS_REGULAR_EXPRESSION "\"scripts\":126.*\"ok\":true")
    add_test(NAME story_bundle_cli.script_id
      COMMAND dg_story_bundle_cli --script cs_battle_start)
    set_tests_properties(story_bundle_cli.script_id PROPERTIES
      PASS_REGULAR_EXPRESSION "status=Finished")
  endif()
  add_test(NAME dg_story_tests.all COMMAND dg_story_tests)

  add_executable(dg_bar_rules_tests test_bar_rules.cpp test_bar_rule_vectors.cpp)
  target_include_directories(dg_bar_rules_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}")
  target_link_libraries(dg_bar_rules_tests PRIVATE dg_bar_rules dg_gameplay_data dg_warnings)
  target_compile_definitions(dg_bar_rules_tests PRIVATE
    DG_BAR_RULE_VECTORS_PATH="${CMAKE_SOURCE_DIR}/analysis/gameplay/bar_rule_vectors.json")
  add_test(NAME dg_bar_rules_tests COMMAND dg_bar_rules_tests)

  add_executable(dg_bar_runtime_tests test_bar_runtime.cpp)
  target_include_directories(dg_bar_runtime_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}")
  target_link_libraries(dg_bar_runtime_tests PRIVATE dg_bar_runtime dg_warnings)
  target_compile_definitions(dg_bar_runtime_tests PRIVATE
    DG_GAMEPLAY_DATA_DIR="${CMAKE_SOURCE_DIR}/data/gameplay")
  add_test(NAME dg_bar_runtime_tests COMMAND dg_bar_runtime_tests)
endif()

# g04 Fam character animation / trick sequence runtime (family + sequence
# player + trick cut-in reconstruction). Host media fixtures are synthetic
# DGFV clips written to a temp directory during the test run.
add_executable(dg_fam_runtime_tests
  test_fam_runtime.cpp
  test_fam_media.cpp
  test_fam_sequence.cpp
  test_fam_skill_runtime.cpp
  test_framework.cpp
)
target_include_directories(dg_fam_runtime_tests PRIVATE
  "${CMAKE_CURRENT_SOURCE_DIR}"
  "${CMAKE_SOURCE_DIR}/src"
)
target_link_libraries(dg_fam_runtime_tests PRIVATE dg_fam_runtime dg_warnings)
target_compile_definitions(dg_fam_runtime_tests PRIVATE
  DG_FAM_MANIFEST_PATH="${CMAKE_SOURCE_DIR}/analysis/gameplay/fam_runtime_manifest.json"
  DG_FAM_VECTORS_PATH="${CMAKE_CURRENT_SOURCE_DIR}/vectors/p16_agent15_fam_vectors.json"
)
if(NOT DG_TARGET_PS4)
  add_test(NAME dg_fam_runtime_tests COMMAND dg_fam_runtime_tests)
endif()

# r19 Fam animation integration: catalog joins, render bridge and deterministic
# headless host trace. Atlas pages, DGFV clips and prepared-movie payloads are
# synthetic fixtures generated in temp directories; manifests are committed.
add_executable(dg_fam_integration_tests
  test_fam_integration.cpp
  test_framework.cpp
)
target_include_directories(dg_fam_integration_tests PRIVATE
  "${CMAKE_CURRENT_SOURCE_DIR}"
  "${CMAKE_SOURCE_DIR}/src"
)
target_link_libraries(dg_fam_integration_tests PRIVATE dg_fam_integration dg_warnings)
target_compile_definitions(dg_fam_integration_tests PRIVATE
  DG_FAM_MANIFEST_PATH="${CMAKE_SOURCE_DIR}/analysis/gameplay/fam_runtime_manifest.json"
  DG_FAM_FLIPBOOK_MANIFEST_PATH="${CMAKE_SOURCE_DIR}/analysis/flipbooks/flipbook_manifest.json"
  DG_FAM_MOVIES_MANIFEST_PATH="${CMAKE_SOURCE_DIR}/analysis/video/prepared_movies_manifest.json"
  DG_FAM_MODEL_FRAGMENT_PATH="${CMAKE_SOURCE_DIR}/analysis/models/model_fragment.json"
  DG_FAM_AUDIO_METADATA_PATH="${CMAKE_SOURCE_DIR}/data/gameplay/audio_metadata.json"
)
if(NOT DG_TARGET_PS4)
  add_test(NAME dg_fam_integration_tests COMMAND dg_fam_integration_tests)
endif()

# p16 agent-59 independent FAM edge/negative-control JSONL conformance harness.
# Additive helper slice: reads the generated vector file, links the recovered
# Fam runtime, and reports native-pass vs known-open divergences.
if(TARGET dg_fam_runtime)
  add_executable(dg_p16_agent59_fam_conformance
    gameplay/p16_agent59/p16_agent59_fam_conformance.cpp
  )
  target_include_directories(dg_p16_agent59_fam_conformance PRIVATE
    "${CMAKE_SOURCE_DIR}/src"
  )
  target_link_libraries(dg_p16_agent59_fam_conformance PRIVATE
    dg_fam_runtime
    dg_warnings
  )
  target_compile_features(dg_p16_agent59_fam_conformance PRIVATE cxx_std_17)
  if(NOT DG_TARGET_PS4)
    add_test(NAME gameplay.p16_agent59_fam_conformance
      COMMAND dg_p16_agent59_fam_conformance
        "${CMAKE_SOURCE_DIR}/analysis/gameplay/p16_agent59_fam_edge_vectors.json")
  endif()
endif()
