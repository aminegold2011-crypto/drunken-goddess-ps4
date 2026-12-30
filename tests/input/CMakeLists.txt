cmake_minimum_required(VERSION 3.16)

if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(dg_input_tests LANGUAGES CXX)
  set(CMAKE_CXX_STANDARD 17)
  set(CMAKE_CXX_STANDARD_REQUIRED ON)
  set(CMAKE_CXX_EXTENSIONS OFF)
  enable_testing()
endif()

if(NOT TARGET dg_input)
  # Host tests compile src/input/ps4_input.cpp themselves against the fake
  # <orbis/Pad.h> stub + fake_sce_pad.cpp below, so dg_input must not select the
  # real PS4 SDK source/Target here (normal variable wins over the option()).
  set(DG_INPUT_BUILD_PS4_SCE_PAD OFF)
  add_subdirectory(../../src/input dg_input_build)
endif()

add_executable(dg_input_tests
  ../../src/input/ps4_input.cpp
  ../../src/input/ps4_runtime_input_sce.cpp
  ../../src/input/ps4_user_service_sce.cpp
  fake_sce_pad.cpp
  fake_sce_user_service.cpp
  test_deadzone.cpp
  test_gamepad.cpp
  test_keyboard.cpp
  test_main.cpp
  test_manifest.cpp
  test_ps4_hook.cpp
  test_ps4_input.cpp
  test_ps4_integration.cpp
  test_scripted.cpp
  test_uinav_repeat.cpp
)

target_include_directories(dg_input_tests PRIVATE fake_orbis)
target_link_libraries(dg_input_tests PRIVATE dg_input)
target_compile_features(dg_input_tests PRIVATE cxx_std_17)

if(MSVC)
  target_compile_options(dg_input_tests PRIVATE /W4 /utf-8)
else()
  target_compile_options(dg_input_tests PRIVATE -Wall -Wextra -Wpedantic -Werror)
endif()

add_test(NAME dg_input_tests COMMAND dg_input_tests)
