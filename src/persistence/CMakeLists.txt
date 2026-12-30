cmake_minimum_required(VERSION 3.16)

# r28 runtime save/profile/settings persistence service.
# Separate from dg_save so the standalone save codec library/tests stay
# dependency-free (no platform or boot_sequence link).
set(DG_PERSISTENCE_SOURCES
  src/paths.cpp
  src/language.cpp
  src/slot.cpp
  src/service.cpp
  src/boot_adapter.cpp
  src/bcs_slots.cpp
)

add_library(dg_persistence STATIC ${DG_PERSISTENCE_SOURCES})
add_library(dg::persistence ALIAS dg_persistence)

target_include_directories(dg_persistence PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include>
)
target_compile_features(dg_persistence PUBLIC cxx_std_17)
if(MSVC)
  target_compile_options(dg_persistence PRIVATE /W4 /permissive- /utf-8)
  target_compile_definitions(dg_persistence PRIVATE _CRT_SECURE_NO_WARNINGS)
else()
  target_compile_options(dg_persistence PRIVATE -Wall -Wextra -Wpedantic)
endif()
target_link_libraries(dg_persistence PUBLIC dg_save dg_platform dg_boot_sequence PRIVATE dg_warnings)
