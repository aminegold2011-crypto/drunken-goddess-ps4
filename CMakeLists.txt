cmake_minimum_required(VERSION 3.16)
project(drunken_goddess_reflux_host LANGUAGES CXX)

# Minimal host build for the clean-room core. Task d01 owns the full project
# skeleton (src/main.cpp, src/core, root tooling); when merging, keep
# add_subdirectory(src/render) and add_subdirectory(tests/render) (with CTest)
# in the unified root CMakeLists.txt.

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

if(NOT CMAKE_BUILD_TYPE AND NOT CMAKE_CONFIGURATION_TYPES)
  set(CMAKE_BUILD_TYPE Release CACHE STRING "Build type" FORCE)
endif()

option(DG_BUILD_RENDER_TESTS "Build renderer host tests" ON)

add_subdirectory(src/render)

if(DG_BUILD_RENDER_TESTS)
  enable_testing()
  add_subdirectory(tests/render)
endif()
