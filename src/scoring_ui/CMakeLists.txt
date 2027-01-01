cmake_minimum_required(VERSION 3.16)
if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(dg_scoring_ui LANGUAGES CXX)
endif()

function(dg_scoring_ui_apply_warnings target)
  if(TARGET dg_warnings)
    target_link_libraries(${target} PRIVATE dg_warnings)
  elseif(MSVC)
    target_compile_options(${target} PRIVATE /W4 /permissive- /utf-8 /Zc:__cplusplus)
  else()
    target_compile_options(${target} PRIVATE -Wall -Wextra -Wpedantic)
  endif()
endfunction()

# r17 scoring / difficulty / result-screen UI adapter over g02 dg_scoring and
# the d06 dg_ui ScreenRuntime. Standalone-friendly: pulls in dg_scoring and
# dg_ui when they are not already part of the build.
if(NOT TARGET dg_scoring)
  add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../gameplay
                   ${CMAKE_CURRENT_BINARY_DIR}/dg_scoring_dep)
endif()
if(NOT TARGET dg_ui)
  add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../ui
                   ${CMAKE_CURRENT_BINARY_DIR}/dg_ui_dep)
endif()

add_library(dg_scoring_ui STATIC
  scoring_ui.cpp
  recovered_result_composition.cpp
)
add_library(dg::scoring_ui ALIAS dg_scoring_ui)
target_include_directories(dg_scoring_ui PUBLIC
  "${CMAKE_CURRENT_SOURCE_DIR}/../.."
  "${CMAKE_CURRENT_SOURCE_DIR}/.."
)
target_compile_features(dg_scoring_ui PUBLIC cxx_std_17)
set_target_properties(dg_scoring_ui PROPERTIES CXX_EXTENSIONS OFF)
target_link_libraries(dg_scoring_ui PUBLIC dg_scoring dg_ui)
dg_scoring_ui_apply_warnings(dg_scoring_ui)
