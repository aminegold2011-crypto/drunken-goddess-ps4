cmake_minimum_required(VERSION 3.16)

# Host tests for the s15 standalone device probe core. The probe core and
# probe-local fakes are compiled directly into the test executable so the test
# does not depend on the probe binary being built first.
add_executable(dg_ps4_probe_tests
  test_ps4_probe.cpp
  ${CMAKE_CURRENT_SOURCE_DIR}/../../src/probe/ps4_probe_core.cpp
  ${CMAKE_CURRENT_SOURCE_DIR}/../../src/probe/ps4_probe_host_fakes.cpp
)

target_include_directories(dg_ps4_probe_tests PRIVATE
  "${CMAKE_CURRENT_SOURCE_DIR}/../../src"
)
target_compile_features(dg_ps4_probe_tests PRIVATE cxx_std_17)
set_target_properties(dg_ps4_probe_tests PROPERTIES CXX_EXTENSIONS OFF)
target_link_libraries(dg_ps4_probe_tests PRIVATE
  dg_platform
  dg_audio
  dg_input
  dg_video
  dg_warnings
)

if(NOT DG_TARGET_PS4 AND NOT CMAKE_SYSTEM_NAME STREQUAL "Orbis" AND NOT CMAKE_SYSTEM_NAME STREQUAL "PS4")
  add_test(NAME dg_ps4_probe_tests COMMAND dg_ps4_probe_tests)
endif()
