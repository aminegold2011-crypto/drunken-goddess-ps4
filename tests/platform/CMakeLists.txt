add_library(dg_platform_testplugin SHARED test_plugin.cpp)
target_compile_features(dg_platform_testplugin PRIVATE cxx_std_17)
set_target_properties(dg_platform_testplugin PROPERTIES
  WINDOWS_EXPORT_ALL_SYMBOLS ON
  CXX_EXTENSIONS OFF
)

function(dg_add_platform_test test_name source_file)
  add_executable(${test_name} ${source_file})
  target_link_libraries(${test_name} PRIVATE dg::platform)
  target_compile_features(${test_name} PRIVATE cxx_std_17)
  set_target_properties(${test_name} PROPERTIES CXX_EXTENSIONS OFF)
  if(WIN32)
    target_compile_definitions(${test_name} PRIVATE _CRT_SECURE_NO_WARNINGS)
  endif()
  if(MSVC)
    target_compile_options(${test_name} PRIVATE /W4 /permissive- /utf-8)
  else()
    target_compile_options(${test_name} PRIVATE -Wall -Wextra)
  endif()
  add_test(NAME ${test_name} COMMAND ${test_name})
  set_tests_properties(${test_name} PROPERTIES TIMEOUT 60 LABELS "platform;unit")
endfunction()

dg_add_platform_test(dg_test_paths test_paths.cpp)
dg_add_platform_test(dg_test_file test_file.cpp)
dg_add_platform_test(dg_test_timer test_timer.cpp)
dg_add_platform_test(dg_test_thread test_thread.cpp)
dg_add_platform_test(dg_test_library test_library.cpp)
dg_add_platform_test(dg_test_window test_window.cpp)
dg_add_platform_test(dg_test_platform test_platform.cpp)

target_compile_definitions(dg_test_library PRIVATE
  DG_TEST_PLUGIN_PATH="$<TARGET_FILE:dg_platform_testplugin>")
add_dependencies(dg_test_library dg_platform_testplugin)
