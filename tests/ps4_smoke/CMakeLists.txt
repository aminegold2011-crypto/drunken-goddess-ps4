cmake_minimum_required(VERSION 3.16)

# Host tests for the p65 PS4 input/save smoke core.
#
# Compiles the same src/ps4_smoke/ps4_input_save_smoke.cpp used by the PS4
# payload, plus the real OpenOrbis SCE glue translation units
# (ps4_input.cpp / ps4_user_service_sce.cpp / ps4_runtime_input_sce.cpp)
# against tests/input/fake_orbis headers and the fake scePad/sceUserService
# library sources, so the full Ps4RuntimeInput path is exercised on host.
add_executable(dg_ps4_smoke_tests
  test_ps4_smoke.cpp
  ../input/test_main.cpp
  ${CMAKE_CURRENT_SOURCE_DIR}/../../src/ps4_smoke/ps4_input_save_smoke.cpp
  ${CMAKE_CURRENT_SOURCE_DIR}/../../src/input/ps4_input.cpp
  ${CMAKE_CURRENT_SOURCE_DIR}/../../src/input/ps4_runtime_input_sce.cpp
  ${CMAKE_CURRENT_SOURCE_DIR}/../../src/input/ps4_user_service_sce.cpp
  ${CMAKE_CURRENT_SOURCE_DIR}/../input/fake_sce_pad.cpp
  ${CMAKE_CURRENT_SOURCE_DIR}/../input/fake_sce_user_service.cpp
)

target_include_directories(dg_ps4_smoke_tests PRIVATE
  "${CMAKE_CURRENT_SOURCE_DIR}/../../src"
  "${CMAKE_CURRENT_SOURCE_DIR}/../input"
  "${CMAKE_CURRENT_SOURCE_DIR}/../input/fake_orbis"
)
target_compile_features(dg_ps4_smoke_tests PRIVATE cxx_std_17)
set_target_properties(dg_ps4_smoke_tests PROPERTIES CXX_EXTENSIONS OFF)

target_link_libraries(dg_ps4_smoke_tests PRIVATE
  dg_input
  dg_persistence
  dg_save
  dg_platform
  dg_warnings
)

if(DG_WARNINGS_AS_ERRORS)
  if(MSVC)
    target_compile_options(dg_ps4_smoke_tests PRIVATE /WX)
  else()
    target_compile_options(dg_ps4_smoke_tests PRIVATE -Werror)
  endif()
endif()

if(NOT DG_TARGET_PS4 AND NOT CMAKE_SYSTEM_NAME STREQUAL "Orbis" AND NOT CMAKE_SYSTEM_NAME STREQUAL "PS4")
  add_test(NAME dg_ps4_smoke_tests COMMAND dg_ps4_smoke_tests)
endif()
