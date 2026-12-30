cmake_minimum_required(VERSION 3.16)
if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(dg_text_tests LANGUAGES CXX)
  set(CMAKE_CXX_STANDARD 17)
  set(CMAKE_CXX_STANDARD_REQUIRED ON)
  set(CMAKE_CXX_EXTENSIONS OFF)
  enable_testing()
endif()

if(NOT TARGET dg_text)
  add_subdirectory(../../src/text ${CMAKE_CURRENT_BINARY_DIR}/dg_text)
endif()

add_executable(test_text test_text.cpp)
target_link_libraries(test_text PRIVATE dg_text)
target_compile_features(test_text PRIVATE cxx_std_17)
set_target_properties(test_text PROPERTIES CXX_EXTENSIONS OFF)
target_compile_definitions(test_text PRIVATE
  DG_TEXT_FIXTURE_DIR="${CMAKE_CURRENT_SOURCE_DIR}/fixtures"
  DG_TEXT_REPO_ROOT="${CMAKE_CURRENT_SOURCE_DIR}/../.."
)
if(TARGET dg_warnings)
  target_link_libraries(test_text PRIVATE dg_warnings)
elseif(MSVC)
  target_compile_options(test_text PRIVATE /W4 /permissive- /utf-8 /Zc:__cplusplus)
else()
  target_compile_options(test_text PRIVATE -Wall -Wextra -Wpedantic)
endif()

add_test(NAME text_runtime COMMAND test_text)
