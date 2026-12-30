# r12 real-data boot-to-title runtime slice tests (host only).
add_executable(dg_boot_slice_tests
  test_boot_slice.cpp
  ${CMAKE_SOURCE_DIR}/tests/test_framework.cpp
)
target_include_directories(dg_boot_slice_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_link_libraries(dg_boot_slice_tests PRIVATE dg_boot_slice dg_warnings)
target_compile_features(dg_boot_slice_tests PRIVATE cxx_std_17)
set_target_properties(dg_boot_slice_tests PROPERTIES CXX_EXTENSIONS OFF)
target_compile_definitions(dg_boot_slice_tests PRIVATE
  DG_BOOTSLICE_REPO_ROOT="${CMAKE_CURRENT_SOURCE_DIR}/../.."
)

set(DG_BOOTSLICE_GOLDEN "${CMAKE_CURRENT_SOURCE_DIR}/golden/boot_slice_golden.txt")

if(NOT DG_TARGET_PS4)
  add_test(NAME dg_boot_slice_tests COMMAND dg_boot_slice_tests)

  add_test(
    NAME boot_slice_cli_golden
    COMMAND dg_boot_slice_cli
            --repo-root "${CMAKE_CURRENT_SOURCE_DIR}/../.."
            --output-dir "${CMAKE_CURRENT_BINARY_DIR}/cli_output"
            --fresh
            --verify-golden "${DG_BOOTSLICE_GOLDEN}"
  )
  set_tests_properties(boot_slice_cli_golden PROPERTIES
    PASS_REGULAR_EXPRESSION "golden_verified=[0-9]+ keys"
  )
endif()
