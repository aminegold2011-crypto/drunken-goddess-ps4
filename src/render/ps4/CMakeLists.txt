cmake_minimum_required(VERSION 3.16)
project(dg_ps4_render_proto LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

# Host prototype target: software reference backend + host stubs for the PS4
# backends. See README.md for the PS4 cross-compile command lines.
option(DG_PS4_GNM "Compile the PS4 GNM backend instead of the host stub (needs OpenGNM + OpenOrbis headers)" OFF)
set(OPENGNM_INCLUDE_DIR "" CACHE PATH "OpenGNM include/ directory")
set(OPENORBIS_INCLUDE_DIR "" CACHE PATH "OpenOrbis include/ directory (contains orbis/VideoOut.h)")

add_executable(dg_ps4_render_proto
    host_main.cpp
    sw_renderer.cpp
    gnm_backend.cpp
    vulkan_backend.cpp)

if(MSVC)
    target_compile_options(dg_ps4_render_proto PRIVATE /W4 /permissive-)
else()
    target_compile_options(dg_ps4_render_proto PRIVATE -Wall -Wextra -Wpedantic)
endif()

if(DG_PS4_GNM)
    if(NOT OPENGNM_INCLUDE_DIR OR NOT OPENORBIS_INCLUDE_DIR)
        message(FATAL_ERROR "DG_PS4_GNM=ON requires -DOPENGNM_INCLUDE_DIR=... and -DOPENORBIS_INCLUDE_DIR=...")
    endif()
    target_compile_definitions(dg_ps4_render_proto PRIVATE DG_PS4_GNM=1)
    target_include_directories(dg_ps4_render_proto PRIVATE
        ${OPENGNM_INCLUDE_DIR}
        ${OPENORBIS_INCLUDE_DIR})
    target_sources(dg_ps4_render_proto PRIVATE gnm_videoout_ps4.cpp)
endif()
