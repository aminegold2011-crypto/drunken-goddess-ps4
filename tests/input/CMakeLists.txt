cmake_minimum_required(VERSION 3.16)
project(dg_input_tests LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

add_subdirectory(../../src/input dg_input_build)

add_executable(dg_input_tests
  test_deadzone.cpp
  test_gamepad.cpp
  test_keyboard.cpp
  test_main.cpp
  test_manifest.cpp
  test_ps4_hook.cpp
  test_scripted.cpp
)

target_link_libraries(dg_input_tests PRIVATE dg_input)

if(MSVC)
  target_compile_options(dg_input_tests PRIVATE /W4 /utf-8)
else()
  target_compile_options(dg_input_tests PRIVATE -Wall -Wextra -Wpedantic -Werror)
endif()

enable_testing()
add_test(NAME dg_input_tests COMMAND dg_input_tests)
