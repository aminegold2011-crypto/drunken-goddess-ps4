cmake_minimum_required(VERSION 3.16)

if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(dgpack LANGUAGES CXX)
  enable_testing()
  set(DGPACK_STANDALONE ON)
else()
  set(DGPACK_STANDALONE OFF)
endif()

option(DGPACK_USE_SYSTEM_ZLIB
       "Decode zlib entries with system zlib instead of the bundled inflate" OFF)
if(DGPACK_STANDALONE)
  option(DGPACK_BUILD_TESTS "Build dgpack host tests" ON)
else()
  option(DGPACK_BUILD_TESTS "Build dgpack host tests" OFF)
endif()

add_library(dgpack STATIC
  dgpack.cpp
  crc32.cpp
  inflate.cpp
  sha256.cpp
  manifest_json.cpp
  asset_manifest.cpp
  asset_registry.cpp
)
add_library(dg::assets ALIAS dgpack)
target_include_directories(dgpack PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_compile_features(dgpack PUBLIC cxx_std_17)
if(MSVC)
  target_compile_options(dgpack PRIVATE /W4)
else()
  target_compile_options(dgpack PRIVATE -Wall -Wextra -Wpedantic)
endif()

if(DGPACK_USE_SYSTEM_ZLIB)
  find_package(ZLIB REQUIRED)
  target_link_libraries(dgpack PUBLIC ZLIB::ZLIB)
  target_compile_definitions(dgpack PUBLIC DGPACK_USE_SYSTEM_ZLIB=1)
endif()

if(DGPACK_BUILD_TESTS)
  get_filename_component(DGPACK_REPO_ROOT "${CMAKE_CURRENT_SOURCE_DIR}/../.." ABSOLUTE)
  set(DGPACK_FIXTURE_DIR "${DGPACK_REPO_ROOT}/tests/fixtures/dgpack")
  set(DGPACK_TEST_FIXTURE_PATH "${DGPACK_FIXTURE_DIR}/sample.dgpack")
  set(DGPACK_TEST_FIXTURE_SOURCE_DIR "${DGPACK_FIXTURE_DIR}/source")
  set(DGPACK_TEST_FIXTURE_ENTRY_COUNT 13)
  configure_file(
    "${DGPACK_REPO_ROOT}/tests/assets/dgpack_test_config.h.in"
    "${CMAKE_CURRENT_BINARY_DIR}/dgpack_test_config.h"
    @ONLY
  )

  add_executable(dgpack_tests "${DGPACK_REPO_ROOT}/tests/assets/test_dgpack.cpp")
  target_link_libraries(dgpack_tests PRIVATE dgpack)
  target_include_directories(dgpack_tests PRIVATE "${CMAKE_CURRENT_BINARY_DIR}")
  target_compile_features(dgpack_tests PRIVATE cxx_std_17)
  if(MSVC)
    target_compile_options(dgpack_tests PRIVATE /W4)
  else()
    target_compile_options(dgpack_tests PRIVATE -Wall -Wextra -Wpedantic)
  endif()

  # Small machine-readable reader probe used by the Python asset pipeline gate
  # (tools/assets/check_asset_pipeline.py) to cross-check the Python and C++
  # dgpack implementations, and as a CTest smoke test on the fixture pack.
  add_executable(dgpack_probe "${DGPACK_REPO_ROOT}/tests/assets/dgpack_probe.cpp")
  target_link_libraries(dgpack_probe PRIVATE dgpack)
  target_compile_features(dgpack_probe PRIVATE cxx_std_17)
  if(MSVC)
    target_compile_options(dgpack_probe PRIVATE /W4)
  else()
    target_compile_options(dgpack_probe PRIVATE -Wall -Wextra -Wpedantic)
  endif()
  add_test(NAME dgpack_cpp_probe_fixture COMMAND dgpack_probe "${DGPACK_TEST_FIXTURE_PATH}")

  find_package(Python3 COMPONENTS Interpreter QUIET)
  set(DGPACK_TEST_ARGS "${DGPACK_TEST_FIXTURE_PATH}")
  if(Python3_Interpreter_FOUND)
    set(DGPACK_TOOLS_DIR "${DGPACK_REPO_ROOT}/tools/assets")
    set(DGPACK_REGEN_DIR "${CMAKE_CURRENT_BINARY_DIR}/regen_fixture")
    set(DGPACK_REGEN_STAMP "${DGPACK_REGEN_DIR}/.stamp")
    file(GLOB DGPACK_REGEN_SOURCES CONFIGURE_DEPENDS
      "${DGPACK_TOOLS_DIR}/dgpack.py"
      "${DGPACK_TOOLS_DIR}/make_fixture.py"
      "${DGPACK_TEST_FIXTURE_PATH}"
    )
    add_custom_command(
      OUTPUT "${DGPACK_REGEN_STAMP}"
      COMMAND "${CMAKE_COMMAND}" -E make_directory "${DGPACK_REGEN_DIR}"
      COMMAND "${Python3_EXECUTABLE}" "${DGPACK_TOOLS_DIR}/make_fixture.py"
              --out-dir "${DGPACK_REGEN_DIR}" --extra --quiet
      COMMAND "${CMAKE_COMMAND}" -E touch "${DGPACK_REGEN_STAMP}"
      DEPENDS ${DGPACK_REGEN_SOURCES}
      COMMENT "Generating regenerated dgpack fixture packs (Python packer)"
      VERBATIM
    )
    add_custom_target(dgpack_regen_fixture ALL DEPENDS "${DGPACK_REGEN_STAMP}")
    add_dependencies(dgpack_tests dgpack_regen_fixture)
    list(APPEND DGPACK_TEST_ARGS "${DGPACK_REGEN_DIR}")
  endif()

  add_test(NAME dgpack_cpp_tests COMMAND dgpack_tests ${DGPACK_TEST_ARGS})

  if(Python3_Interpreter_FOUND)
    add_test(NAME dgpack_python_tests
      COMMAND "${Python3_EXECUTABLE}" "${DGPACK_TOOLS_DIR}/test_dgpack.py"
              --fixture-dir "${DGPACK_FIXTURE_DIR}"
    )
    add_test(NAME dgpack_cli_verify_fixture
      COMMAND "${Python3_EXECUTABLE}" "${DGPACK_TOOLS_DIR}/dgpack.py"
              verify "${DGPACK_TEST_FIXTURE_PATH}"
    )
    add_test(NAME dgpack_cli_list_fixture
      COMMAND "${Python3_EXECUTABLE}" "${DGPACK_TOOLS_DIR}/dgpack.py"
              list "${DGPACK_TEST_FIXTURE_PATH}"
    )
  endif()

  # --- AssetRegistry tests (task r10) -------------------------------------
  add_executable(asset_registry_tests
    "${DGPACK_REPO_ROOT}/tests/assets/test_asset_registry.cpp"
  )
  target_link_libraries(asset_registry_tests PRIVATE dgpack)
  target_compile_features(asset_registry_tests PRIVATE cxx_std_17)
  if(MSVC)
    target_compile_options(asset_registry_tests PRIVATE /W4)
  else()
    target_compile_options(asset_registry_tests PRIVATE -Wall -Wextra -Wpedantic)
  endif()

  if(Python3_Interpreter_FOUND)
    set(ASSET_REGISTRY_FIXTURE_DIR
        "${CMAKE_CURRENT_BINARY_DIR}/asset_registry_fixture")
    set(ASSET_REGISTRY_FIXTURE_STAMP
        "${CMAKE_CURRENT_BINARY_DIR}/asset_registry_fixture.stamp")
    set(ASSET_REGISTRY_FIXTURE_GEN
        "${DGPACK_REPO_ROOT}/tests/assets/make_asset_registry_fixture.py")
    file(GLOB ASSET_REGISTRY_FIXTURE_DEPS CONFIGURE_DEPENDS
      "${DGPACK_REPO_ROOT}/tests/assets/make_asset_registry_fixture.py"
      "${DGPACK_REPO_ROOT}/tools/assets/build_manifest.py"
      "${DGPACK_REPO_ROOT}/tools/assets/dgpack.py"
      "${DGPACK_REPO_ROOT}/tools/ps4/validate_asset_manifest.py"
      "${DGPACK_REPO_ROOT}/docs/ps4/asset_manifest.schema.json"
      "${DGPACK_REPO_ROOT}/tests/fixtures/manifest_builder/fragments/*.json"
      "${DGPACK_REPO_ROOT}/tests/fixtures/manifest_builder/source/*/*"
      "${DGPACK_REPO_ROOT}/tests/fixtures/asset_registry/fragments/*.json"
    )
    add_custom_command(
      OUTPUT "${ASSET_REGISTRY_FIXTURE_STAMP}"
      COMMAND "${Python3_EXECUTABLE}" "${ASSET_REGISTRY_FIXTURE_GEN}"
              --out-dir "${ASSET_REGISTRY_FIXTURE_DIR}" --quiet
      COMMAND "${CMAKE_COMMAND}" -E touch "${ASSET_REGISTRY_FIXTURE_STAMP}"
      DEPENDS ${ASSET_REGISTRY_FIXTURE_DEPS}
      COMMENT "Generating synthetic multi-pack AssetRegistry fixture"
      VERBATIM
    )
    add_custom_target(asset_registry_fixture ALL
      DEPENDS "${ASSET_REGISTRY_FIXTURE_STAMP}")
    add_dependencies(asset_registry_tests asset_registry_fixture)

    add_test(NAME asset_registry_cpp_tests
      COMMAND asset_registry_tests "${ASSET_REGISTRY_FIXTURE_DIR}"
    )
    add_test(NAME asset_registry_fixture_validator
      COMMAND "${Python3_EXECUTABLE}"
              "${DGPACK_REPO_ROOT}/tools/ps4/validate_asset_manifest.py"
              "${ASSET_REGISTRY_FIXTURE_DIR}/manifest.json"
              --root "${ASSET_REGISTRY_FIXTURE_DIR}"
              --verify-payloads --no-jsonschema
    )
  endif()
endif()
