cmake_minimum_required(VERSION 3.16)
if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(dg_loc_ui LANGUAGES CXX)
endif()

function(dg_loc_ui_apply_warnings target)
  if(TARGET dg_warnings)
    target_link_libraries(${target} PRIVATE dg_warnings)
  elseif(MSVC)
    target_compile_options(${target} PRIVATE /W4 /permissive- /utf-8 /Zc:__cplusplus)
  else()
    target_compile_options(${target} PRIVATE -Wall -Wextra -Wpedantic)
  endif()
endfunction()

# r22 core: localization index + tables + font catalog/cmap + baked atlas
# reader + runtime facade. Relies on d10 dg_text and d05 dg_ui (FontStack).
add_library(dg_loc_ui STATIC
  font_atlas_reader.cpp
  font_catalog.cpp
  loc_ui_runtime.cpp
)
add_library(dg::loc_ui ALIAS dg_loc_ui)
target_include_directories(dg_loc_ui PUBLIC
  "${CMAKE_CURRENT_SOURCE_DIR}/../.."
  "${CMAKE_CURRENT_SOURCE_DIR}/.."
)
target_compile_features(dg_loc_ui PUBLIC cxx_std_17)
set_target_properties(dg_loc_ui PROPERTIES CXX_EXTENSIONS OFF)
target_link_libraries(dg_loc_ui PUBLIC dg_text dg_ui)
if(TARGET dg_render)
  # dg_ui links dg_render when built inside the root project; keep that
  # transitive dependency explicit for standalone builds as well.
endif()
dg_loc_ui_apply_warnings(dg_loc_ui)

# Optional g06 boot bridge; built whenever the boot sequence target exists.
if(TARGET dg_boot_sequence)
  add_library(dg_loc_ui_boot STATIC loc_ui_boot.cpp)
  add_library(dg::loc_ui::boot ALIAS dg_loc_ui_boot)
  target_include_directories(dg_loc_ui_boot PUBLIC
    "${CMAKE_CURRENT_SOURCE_DIR}/../.."
    "${CMAKE_CURRENT_SOURCE_DIR}/.."
  )
  target_compile_features(dg_loc_ui_boot PUBLIC cxx_std_17)
  set_target_properties(dg_loc_ui_boot PROPERTIES CXX_EXTENSIONS OFF)
  target_link_libraries(dg_loc_ui_boot PUBLIC dg_loc_ui dg_boot_sequence)
  dg_loc_ui_apply_warnings(dg_loc_ui_boot)

  # Deterministic audit report library + CLI.
  add_library(dg_loc_ui_report STATIC loc_ui_report.cpp)
  add_library(dg::loc_ui::report ALIAS dg_loc_ui_report)
  target_include_directories(dg_loc_ui_report PUBLIC
    "${CMAKE_CURRENT_SOURCE_DIR}/../.."
    "${CMAKE_CURRENT_SOURCE_DIR}/.."
  )
  target_compile_features(dg_loc_ui_report PUBLIC cxx_std_17)
  set_target_properties(dg_loc_ui_report PROPERTIES CXX_EXTENSIONS OFF)
  target_link_libraries(dg_loc_ui_report PUBLIC dg_loc_ui_boot)
  dg_loc_ui_apply_warnings(dg_loc_ui_report)

  add_executable(loc_ui_audit audit_main.cpp)
  target_compile_features(loc_ui_audit PRIVATE cxx_std_17)
  set_target_properties(loc_ui_audit PROPERTIES CXX_EXTENSIONS OFF)
  target_link_libraries(loc_ui_audit PRIVATE dg_loc_ui_report)
  dg_loc_ui_apply_warnings(loc_ui_audit)
else()
  message(STATUS "dg_loc_ui: dg_boot_sequence target not found; boot bridge/report disabled")
endif()
