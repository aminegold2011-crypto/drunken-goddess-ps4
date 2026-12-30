cmake_minimum_required(VERSION 3.16)

# r23 settings menu and pause menu bindings over the d05/dg_ui screen runtime,
# r28 persistence service, r04 audio mixer and r22 localization runtime.
# Screen definitions stay isolated in this module: hosts register them through
# dg::settings_ui::register_screens() / screen_definitions().
set(DG_SETTINGS_UI_SOURCES
  src/settings_options.cpp
  src/settings_ui_screens.cpp
  src/settings_ui_controller.cpp
  src/pause_menu_controller.cpp
)

add_library(dg_settings_ui STATIC ${DG_SETTINGS_UI_SOURCES})
add_library(dg::settings_ui ALIAS dg_settings_ui)

target_include_directories(dg_settings_ui PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include>
)
target_compile_features(dg_settings_ui PUBLIC cxx_std_17)
set_target_properties(dg_settings_ui PROPERTIES CXX_EXTENSIONS OFF)
target_link_libraries(dg_settings_ui
  PUBLIC dg_persistence dg_audio dg_loc_ui dg_ui
  PRIVATE dg_warnings
)
