cmake_minimum_required(VERSION 3.16)

# r12 real-data boot-to-title runtime slice: self-contained module driving the
# g06 BootFlow with converted datasets, r22 localization/font bridge, d05/r06
# widget runtime and r28 persistence.
add_library(dg_boot_slice STATIC
  boot_slice.cpp
)
add_library(dg::bootslice ALIAS dg_boot_slice)

target_include_directories(dg_boot_slice PUBLIC
  "${CMAKE_CURRENT_SOURCE_DIR}/.."
)
target_compile_features(dg_boot_slice PUBLIC cxx_std_17)
set_target_properties(dg_boot_slice PROPERTIES CXX_EXTENSIONS OFF)

target_link_libraries(dg_boot_slice
  PUBLIC
    dg_boot_sequence
    dg_loc_ui_boot
    dg_persistence
    dg_ui
    dg_platform
    dgpack
  PRIVATE
    dg_warnings
)

add_executable(dg_boot_slice_cli boot_slice_main.cpp)
target_link_libraries(dg_boot_slice_cli PRIVATE dg_boot_slice)
target_compile_features(dg_boot_slice_cli PRIVATE cxx_std_17)
set_target_properties(dg_boot_slice_cli PROPERTIES CXX_EXTENSIONS OFF)

if(DG_TARGET_PS4)
  # PS4 integration hooks (mirrors dg_vertical_slice / drunken_goddess).
  if(DEFINED PS4_LINKER_SCRIPT AND PS4_LINKER_SCRIPT)
    target_link_options(dg_boot_slice_cli PRIVATE "-Wl,-T,${PS4_LINKER_SCRIPT}")
  endif()
  if(DEFINED PS4_EXTRA_LINK_LIBRARIES AND PS4_EXTRA_LINK_LIBRARIES)
    target_link_libraries(dg_boot_slice_cli PRIVATE ${PS4_EXTRA_LINK_LIBRARIES})
  endif()
else()
  install(TARGETS dg_boot_slice_cli RUNTIME DESTINATION bin)
endif()
