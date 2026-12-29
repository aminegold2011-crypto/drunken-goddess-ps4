cmake_minimum_required(VERSION 3.16)

if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(dg_save LANGUAGES CXX)
  set(DG_SAVE_TESTS_DEFAULT ON)
else()
  set(DG_SAVE_TESTS_DEFAULT OFF)
endif()

option(DG_SAVE_BUILD_TESTS "Build dg_save host unit tests" ${DG_SAVE_TESTS_DEFAULT})

add_library(dg_save STATIC
  src/json.cpp
  src/save_io.cpp
  src/codec.cpp
  src/settings.cpp
  src/store.cpp
  src/settings_store.cpp
  src/paths.cpp
)
add_library(dg::save ALIAS dg_save)

target_include_directories(dg_save PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include>
)
target_compile_features(dg_save PUBLIC cxx_std_17)

set(DG_SAVE_WARNINGS)
if(MSVC)
  set(DG_SAVE_WARNINGS /W4 /permissive-)
else()
  set(DG_SAVE_WARNINGS -Wall -Wextra -Wpedantic)
endif()
target_compile_options(dg_save PRIVATE ${DG_SAVE_WARNINGS})
if(WIN32)
  target_compile_definitions(dg_save PRIVATE _CRT_SECURE_NO_WARNINGS)
endif()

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
endif()
