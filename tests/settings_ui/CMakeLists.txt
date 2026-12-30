# r23 settings/pause menu binding tests (host only).
add_executable(dg_settings_ui_tests test_settings_ui.cpp)
target_include_directories(dg_settings_ui_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_link_libraries(dg_settings_ui_tests PRIVATE dg_settings_ui dg_warnings)
target_compile_features(dg_settings_ui_tests PRIVATE cxx_std_17)
set_target_properties(dg_settings_ui_tests PROPERTIES CXX_EXTENSIONS OFF)
target_compile_definitions(dg_settings_ui_tests PRIVATE
  DG_SETTINGS_UI_REPO_ROOT="${CMAKE_CURRENT_SOURCE_DIR}/../.."
)
if(NOT DG_TARGET_PS4)
  add_test(NAME dg_settings_ui_tests COMMAND dg_settings_ui_tests)
endif()
