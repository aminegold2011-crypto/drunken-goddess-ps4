cmake_minimum_required(VERSION 3.16)
if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(dg_loc_ui_tests LANGUAGES CXX)
  set(CMAKE_CXX_STANDARD 17)
  set(CMAKE_CXX_STANDARD_REQUIRED ON)
  set(CMAKE_CXX_EXTENSIONS OFF)
  enable_testing()
endif()

if(NOT TARGET dg_loc_ui)
  add_subdirectory(../../src/loc_ui ${CMAKE_CURRENT_BINARY_DIR}/dg_loc_ui)
endif()

add_executable(test_loc_ui test_loc_ui.cpp)
target_link_libraries(test_loc_ui PRIVATE dg_loc_ui)
if(TARGET dg_loc_ui_boot)
  target_link_libraries(test_loc_ui PRIVATE dg_loc_ui_boot)
  target_compile_definitions(test_loc_ui PRIVATE DG_LOC_UI_HAVE_BOOT=1)
endif()
if(TARGET dg_loc_ui_report)
  target_link_libraries(test_loc_ui PRIVATE dg_loc_ui_report)
  target_compile_definitions(test_loc_ui PRIVATE DG_LOC_UI_HAVE_REPORT=1)
endif()
if(TARGET dg_save)
  target_link_libraries(test_loc_ui PRIVATE dg_save)
  target_compile_definitions(test_loc_ui PRIVATE DG_LOC_UI_HAVE_SAVE=1)
endif()
target_compile_features(test_loc_ui PRIVATE cxx_std_17)
set_target_properties(test_loc_ui PROPERTIES CXX_EXTENSIONS OFF)
target_compile_definitions(test_loc_ui PRIVATE
  DG_LOC_UI_REPO_ROOT="${CMAKE_CURRENT_SOURCE_DIR}/../.."
)
if(TARGET dg_warnings)
  target_link_libraries(test_loc_ui PRIVATE dg_warnings)
elseif(MSVC)
  target_compile_options(test_loc_ui PRIVATE /W4 /permissive- /utf-8 /Zc:__cplusplus)
else()
  target_compile_options(test_loc_ui PRIVATE -Wall -Wextra -Wpedantic)
endif()

add_test(NAME loc_ui_runtime COMMAND test_loc_ui)

if(TARGET loc_ui_audit)
  add_test(
    NAME loc_ui_audit_check
    COMMAND loc_ui_audit --repo "${CMAKE_CURRENT_SOURCE_DIR}/../.." --check
  )
endif()
