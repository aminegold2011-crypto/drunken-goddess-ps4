# r11 unified host runtime app shell tests (unit + CLI e2e).
add_executable(dg_runtime_app_tests test_runtime_app.cpp)
target_include_directories(dg_runtime_app_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_link_libraries(dg_runtime_app_tests PRIVATE dg_runtime_app dg_warnings)
target_compile_features(dg_runtime_app_tests PRIVATE cxx_std_17)
set_target_properties(dg_runtime_app_tests PROPERTIES CXX_EXTENSIONS OFF)
target_compile_definitions(dg_runtime_app_tests PRIVATE
  DG_RUNTIME_APP_REPO_ROOT="${CMAKE_CURRENT_SOURCE_DIR}/../.."
)
if(TARGET asset_registry_fixture)
  add_dependencies(dg_runtime_app_tests asset_registry_fixture)
  target_compile_definitions(dg_runtime_app_tests PRIVATE
    DG_RUNTIME_APP_ASSET_FIXTURE_DIR="${CMAKE_BINARY_DIR}/src/assets/asset_registry_fixture"
  )
endif()

if(NOT DG_TARGET_PS4)
  add_test(NAME dg_runtime_app_tests COMMAND dg_runtime_app_tests)
  add_test(NAME dg_runtime_cli_help COMMAND dg_runtime --help)
  add_test(NAME dg_runtime_cli_version COMMAND dg_runtime --version)
  add_test(NAME dg_runtime_cli_self_test COMMAND dg_runtime --self-test)
  add_test(NAME dg_runtime_cli_replay_golden COMMAND dg_runtime --verify-replay-golden)
  add_test(NAME dg_runtime_cli_bad_flag COMMAND dg_runtime --definitely-not-a-flag)
  set_tests_properties(dg_runtime_cli_bad_flag PROPERTIES WILL_FAIL TRUE)

  # p51 parity trace contract/samples/schema tests (pure stdlib Python; the
  # dg_runtime roundtrip subtest runs when the built binary is discoverable).
  find_package(Python3 COMPONENTS Interpreter QUIET)
  if(Python3_Interpreter_FOUND)
    add_test(NAME dg_runtime_parity_trace_python_tests
      COMMAND "${Python3_EXECUTABLE}" "${CMAKE_SOURCE_DIR}/tests/parity/test_trace_contract.py" -v)
  endif()
endif()
