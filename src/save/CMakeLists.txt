cmake_minimum_required(VERSION 3.16)

if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(dg_save LANGUAGES CXX)
  set(DG_SAVE_TESTS_DEFAULT ON)
else()
  set(DG_SAVE_TESTS_DEFAULT OFF)
endif()

option(DG_SAVE_BUILD_TESTS "Build dg_save host unit tests" ${DG_SAVE_TESTS_DEFAULT})

set(DG_SAVE_SOURCES
  src/json.cpp
  src/save_io.cpp
  src/codec.cpp
  src/dgrs.cpp
  src/settings.cpp
  src/game_user_settings.cpp
  src/gameplay.cpp
  src/store.cpp
  src/settings_store.cpp
  src/paths.cpp
  src/gvas.cpp
  src/bcs_save.cpp
  src/bcs_settings_ini.cpp
  src/bcs_paths.cpp
  src/bcs_legacy_scan.cpp
)

set(DG_SAVE_BCS_FIXTURE_DIR "${CMAKE_CURRENT_SOURCE_DIR}/tests/fixtures")

set(DG_SAVE_WARNINGS)
if(MSVC)
  set(DG_SAVE_WARNINGS /W4 /permissive-)
else()
  set(DG_SAVE_WARNINGS -Wall -Wextra -Wpedantic)
endif()

function(dg_save_configure_library target_name)
  target_include_directories(${target_name} PUBLIC
    $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
    $<INSTALL_INTERFACE:include>
  )
  target_compile_features(${target_name} PUBLIC cxx_std_17)
  target_compile_options(${target_name} PRIVATE ${DG_SAVE_WARNINGS})
  if(WIN32)
    target_compile_definitions(${target_name} PRIVATE _CRT_SECURE_NO_WARNINGS)
  endif()
endfunction()

add_library(dg_save STATIC ${DG_SAVE_SOURCES})
add_library(dg::save ALIAS dg_save)
dg_save_configure_library(dg_save)

if(DG_SAVE_BUILD_TESTS)
  enable_testing()
  add_executable(dg_save_tests tests/test_save.cpp)
  target_link_libraries(dg_save_tests PRIVATE dg_save)
  target_compile_features(dg_save_tests PRIVATE cxx_std_17)
  target_compile_options(dg_save_tests PRIVATE ${DG_SAVE_WARNINGS})
  if(WIN32)
    target_compile_definitions(dg_save_tests PRIVATE _CRT_SECURE_NO_WARNINGS)
  endif()
  add_test(NAME dg_save_tests COMMAND dg_save_tests)

  # Second build of the library + tests with DG_PLATFORM_PS4=1 so the PS4
  # branches of default_save_paths()/default_dgrs_save_paths() are exercised
  # on host (no PS4 SDK required; paths.cpp has no PS4-specific includes).
  add_library(dg_save_ps4sim STATIC ${DG_SAVE_SOURCES})
  dg_save_configure_library(dg_save_ps4sim)
  target_compile_definitions(dg_save_ps4sim PRIVATE DG_PLATFORM_PS4=1)

  add_executable(dg_save_tests_ps4sim tests/test_save.cpp)
  target_link_libraries(dg_save_tests_ps4sim PRIVATE dg_save_ps4sim)
  target_compile_features(dg_save_tests_ps4sim PRIVATE cxx_std_17)
  target_compile_options(dg_save_tests_ps4sim PRIVATE ${DG_SAVE_WARNINGS})
  target_compile_definitions(dg_save_tests_ps4sim PRIVATE DG_PLATFORM_PS4=1)
  if(WIN32)
    target_compile_definitions(dg_save_tests_ps4sim PRIVATE _CRT_SECURE_NO_WARNINGS)
  endif()
  add_test(NAME dg_save_tests_ps4sim COMMAND dg_save_tests_ps4sim)

  # Recovered UE 5.8 GVAS / BCS save + GameUserSettings.ini + path tests.
  add_executable(dg_save_bcs_tests tests/test_bcs_save.cpp)
  target_link_libraries(dg_save_bcs_tests PRIVATE dg_save)
  target_compile_features(dg_save_bcs_tests PRIVATE cxx_std_17)
  target_compile_options(dg_save_bcs_tests PRIVATE ${DG_SAVE_WARNINGS})
  target_compile_definitions(dg_save_bcs_tests PRIVATE
    DG_SAVE_FIXTURE_DIR="${DG_SAVE_BCS_FIXTURE_DIR}")
  if(WIN32)
    target_compile_definitions(dg_save_bcs_tests PRIVATE _CRT_SECURE_NO_WARNINGS)
  endif()
  add_test(NAME dg_save_bcs_tests COMMAND dg_save_bcs_tests)

  add_executable(dg_save_bcs_tests_ps4sim tests/test_bcs_save.cpp)
  target_link_libraries(dg_save_bcs_tests_ps4sim PRIVATE dg_save_ps4sim)
  target_compile_features(dg_save_bcs_tests_ps4sim PRIVATE cxx_std_17)
  target_compile_options(dg_save_bcs_tests_ps4sim PRIVATE ${DG_SAVE_WARNINGS})
  target_compile_definitions(dg_save_bcs_tests_ps4sim PRIVATE
    DG_PLATFORM_PS4=1
    DG_SAVE_FIXTURE_DIR="${DG_SAVE_BCS_FIXTURE_DIR}")
  if(WIN32)
    target_compile_definitions(dg_save_bcs_tests_ps4sim PRIVATE _CRT_SECURE_NO_WARNINGS)
  endif()
  add_test(NAME dg_save_bcs_tests_ps4sim COMMAND dg_save_bcs_tests_ps4sim)

  # Recovered legacy DrunkenGoddessReflux/*.sav migration scan (0x1461b0cf0).
  add_executable(dg_save_legacy_scan_tests tests/test_bcs_legacy_scan.cpp)
  target_link_libraries(dg_save_legacy_scan_tests PRIVATE dg_save)
  target_compile_features(dg_save_legacy_scan_tests PRIVATE cxx_std_17)
  target_compile_options(dg_save_legacy_scan_tests PRIVATE ${DG_SAVE_WARNINGS})
  target_compile_definitions(dg_save_legacy_scan_tests PRIVATE
    DG_SAVE_FIXTURE_DIR="${DG_SAVE_BCS_FIXTURE_DIR}")
  if(WIN32)
    target_compile_definitions(dg_save_legacy_scan_tests PRIVATE _CRT_SECURE_NO_WARNINGS)
  endif()
  add_test(NAME dg_save_legacy_scan_tests COMMAND dg_save_legacy_scan_tests)

  add_executable(dg_save_legacy_scan_tests_ps4sim tests/test_bcs_legacy_scan.cpp)
  target_link_libraries(dg_save_legacy_scan_tests_ps4sim PRIVATE dg_save_ps4sim)
  target_compile_features(dg_save_legacy_scan_tests_ps4sim PRIVATE cxx_std_17)
  target_compile_options(dg_save_legacy_scan_tests_ps4sim PRIVATE ${DG_SAVE_WARNINGS})
  target_compile_definitions(dg_save_legacy_scan_tests_ps4sim PRIVATE
    DG_PLATFORM_PS4=1
    DG_SAVE_FIXTURE_DIR="${DG_SAVE_BCS_FIXTURE_DIR}")
  if(WIN32)
    target_compile_definitions(dg_save_legacy_scan_tests_ps4sim PRIVATE _CRT_SECURE_NO_WARNINGS)
  endif()
  add_test(NAME dg_save_legacy_scan_tests_ps4sim COMMAND dg_save_legacy_scan_tests_ps4sim)
endif()
