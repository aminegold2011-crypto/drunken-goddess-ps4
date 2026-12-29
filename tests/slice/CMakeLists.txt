get_filename_component(DG_SLICE_PACK "${CMAKE_CURRENT_SOURCE_DIR}/../fixtures/dgpack/sample.dgpack" ABSOLUTE)
set(DG_SLICE_GOLDEN "${CMAKE_CURRENT_SOURCE_DIR}/golden/vertical_slice_hashes.txt")

add_executable(dg_vertical_slice_tests vertical_slice_tests.cpp)
target_link_libraries(dg_vertical_slice_tests PRIVATE dg_slice dg_warnings)
target_compile_features(dg_vertical_slice_tests PRIVATE cxx_std_17)
set_target_properties(dg_vertical_slice_tests PROPERTIES CXX_EXTENSIONS OFF)

if(NOT DG_TARGET_PS4)
  add_test(
    NAME dg_vertical_slice_tests
    COMMAND dg_vertical_slice_tests
            "${DG_SLICE_PACK}"
            "${DG_SLICE_GOLDEN}"
            "${CMAKE_CURRENT_BINARY_DIR}/e2e_output"
  )

  add_test(
    NAME vertical_slice_cli_golden
    COMMAND dg_vertical_slice
            --pack "${DG_SLICE_PACK}"
            --output-dir "${CMAKE_CURRENT_BINARY_DIR}/cli_output"
            --fresh
            --golden "${DG_SLICE_GOLDEN}"
  )
  set_tests_properties(vertical_slice_cli_golden PROPERTIES
    PASS_REGULAR_EXPRESSION "golden_verified=[0-9]+ keys"
  )

  add_test(
    NAME vertical_slice_cli_null_backend
    COMMAND dg_vertical_slice
            --pack "${DG_SLICE_PACK}"
            --output-dir "${CMAKE_CURRENT_BINARY_DIR}/cli_null_output"
            --fresh
            --backend null
  )
  set_tests_properties(vertical_slice_cli_null_backend PROPERTIES
    PASS_REGULAR_EXPRESSION "backend=null"
  )

  add_test(
    NAME vertical_slice_cli_null_audio
    COMMAND dg_vertical_slice
            --pack "${DG_SLICE_PACK}"
            --output-dir "${CMAKE_CURRENT_BINARY_DIR}/cli_null_audio_output"
            --fresh
            --audio-sink null
  )
  set_tests_properties(vertical_slice_cli_null_audio PROPERTIES
    PASS_REGULAR_EXPRESSION "wav_frames=0"
  )
endif()
