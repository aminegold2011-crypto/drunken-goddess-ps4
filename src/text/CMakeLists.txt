cmake_minimum_required(VERSION 3.16)
if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(dg_text LANGUAGES CXX)
endif()

add_library(dg_text STATIC
  utf8.cpp
  unicode.cpp
  json_lite.cpp
  loc_error.cpp
  loc_language.cpp
  loc_table.cpp
  loc_formatter.cpp
  loc_validation.cpp
  line_wrap.cpp
  loc_runtime.cpp
)
add_library(dg::text ALIAS dg_text)

target_include_directories(dg_text PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/../..")
target_compile_features(dg_text PUBLIC cxx_std_17)
set_target_properties(dg_text PROPERTIES CXX_EXTENSIONS OFF)

if(TARGET dg_warnings)
  target_link_libraries(dg_text PRIVATE dg_warnings)
elseif(MSVC)
  target_compile_options(dg_text PRIVATE /W4 /permissive- /utf-8 /Zc:__cplusplus)
else()
  target_compile_options(dg_text PRIVATE -Wall -Wextra -Wpedantic)
endif()
