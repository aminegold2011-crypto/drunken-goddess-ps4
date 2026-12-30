# s12 PS4 runtime entry facade host tests (portable state machine + port
# contract; no PS4 SDK headers are included).
add_executable(dg_ps4_app_tests test_runtime_facade.cpp)
target_link_libraries(dg_ps4_app_tests PRIVATE dg_ps4_app dg_warnings)
target_compile_features(dg_ps4_app_tests PRIVATE cxx_std_17)
set_target_properties(dg_ps4_app_tests PROPERTIES CXX_EXTENSIONS OFF)
# p29 device marker contract formatters + real persistence/console-command
# helper tests (host only; no PS4 SDK headers).
add_executable(dg_device_markers_tests test_device_markers.cpp)
target_link_libraries(dg_device_markers_tests PRIVATE dg_ps4_app dg_persistence dg_warnings)
target_compile_features(dg_device_markers_tests PRIVATE cxx_std_17)
set_target_properties(dg_device_markers_tests PROPERTIES CXX_EXTENSIONS OFF)
if(NOT DG_TARGET_PS4)
  add_test(NAME dg_ps4_app_tests COMMAND dg_ps4_app_tests)
  add_test(NAME dg_device_markers_tests COMMAND dg_device_markers_tests)
endif()

# p27: PS4 window backend host compile-check/state-machine test
# (DG_PLATFORM_PS4=1, DG_PLATFORM_PS4_SDK=0 without OpenOrbis headers).
add_executable(dg_ps4_window_fallback_tests
  test_ps4_window_fallback.cpp
  ../../src/platform/window.cpp
  ../../src/platform/window_ps4.cpp
)
target_include_directories(dg_ps4_window_fallback_tests PRIVATE
  "${CMAKE_CURRENT_SOURCE_DIR}/../../src"
)
target_compile_definitions(dg_ps4_window_fallback_tests PRIVATE
  DG_PLATFORM_WINDOWS=0 DG_PLATFORM_LINUX=0 DG_PLATFORM_PS4=1
  DG_PLATFORM_PS4_SDK=0
)
target_compile_features(dg_ps4_window_fallback_tests PRIVATE cxx_std_17)
if(MSVC)
  target_compile_options(dg_ps4_window_fallback_tests PRIVATE /W4 /utf-8)
else()
  target_compile_options(dg_ps4_window_fallback_tests PRIVATE -Wall -Wextra -Wpedantic -Werror)
endif()
if(NOT DG_TARGET_PS4)
  add_test(NAME dg_ps4_window_fallback_tests COMMAND dg_ps4_window_fallback_tests)
endif()
