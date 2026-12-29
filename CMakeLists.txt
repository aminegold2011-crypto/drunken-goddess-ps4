cmake_minimum_required(VERSION 3.16)
project(drunken_goddess_reflux_core_state LANGUAGES CXX)

# d08 self-contained host build for the state-stack / event-loop core.
# Source layout matches the repository convention (src/core, src/host, tests);
# d01 owns the canonical multi-target skeleton and can absorb these targets
# unchanged when branches are merged.

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

if(NOT CMAKE_BUILD_TYPE AND NOT CMAKE_CONFIGURATION_TYPES)
  set(CMAKE_BUILD_TYPE RelWithDebInfo CACHE STRING "Build type" FORCE)
endif()

option(DG_BUILD_TESTS "Build host unit tests" ON)

add_library(dg_core_state STATIC
  src/core/event_queue.cpp
  src/core/state_machine.cpp
  src/core/game_loop.cpp
  src/core/placeholder_states.cpp
  src/core/headless_host.cpp
)
target_include_directories(dg_core_state PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/src)
if(MSVC)
  target_compile_options(dg_core_state PRIVATE /W4 /permissive-)
else()
  target_compile_options(dg_core_state PRIVATE -Wall -Wextra -Wpedantic -Wshadow)
endif()

add_executable(dg_headless_loop src/host/headless_main.cpp)
target_link_libraries(dg_headless_loop PRIVATE dg_core_state)

if(DG_BUILD_TESTS)
  enable_testing()
  add_executable(dg_core_state_tests tests/test_state_machine.cpp)
  target_include_directories(dg_core_state_tests PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/tests)
  target_link_libraries(dg_core_state_tests PRIVATE dg_core_state)
  add_test(NAME dg_core_state_tests COMMAND dg_core_state_tests)
endif()
