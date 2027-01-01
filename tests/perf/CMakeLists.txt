add_executable(dg_perf_tests test_perf_harness.cpp)
target_include_directories(dg_perf_tests PRIVATE
  "${CMAKE_SOURCE_DIR}/src"
  "${CMAKE_SOURCE_DIR}/src/perf/include"
)
target_link_libraries(dg_perf_tests PRIVATE dg_perf dg_warnings)
if(WIN32)
  target_link_libraries(dg_perf_tests PRIVATE psapi)
endif()
if(NOT DG_TARGET_PS4)
  add_test(NAME dg_perf_tests COMMAND dg_perf_tests)
endif()
