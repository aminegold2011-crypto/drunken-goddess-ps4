cmake_minimum_required(VERSION 3.16)

if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(dg_render_tests LANGUAGES CXX)
  set(CMAKE_CXX_STANDARD 17)
  set(CMAKE_CXX_STANDARD_REQUIRED ON)
  set(CMAKE_CXX_EXTENSIONS OFF)
  enable_testing()
  if(NOT TARGET dg_render)
    add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../../src/render
                     ${CMAKE_CURRENT_BINARY_DIR}/dg_render)
  endif()
endif()

add_executable(dg_render_tests test_renderer.cpp)
target_link_libraries(dg_render_tests PRIVATE dg_render)
target_compile_definitions(dg_render_tests PRIVATE
  DG_RENDER_GOLDEN_DIR="${CMAKE_CURRENT_SOURCE_DIR}/golden"
)

if(MSVC)
  target_compile_options(dg_render_tests PRIVATE /W4 /permissive-)
else()
  target_compile_options(dg_render_tests PRIVATE -Wall -Wextra -Wpedantic)
endif()

add_test(
  NAME renderer_host
  COMMAND dg_render_tests --output-dir "${CMAKE_CURRENT_BINARY_DIR}/output"
)

add_executable(dg_ps4_gnm_tests test_ps4_gnm_backend.cpp)
target_link_libraries(dg_ps4_gnm_tests PRIVATE dg_render)
if(MSVC)
  target_compile_options(dg_ps4_gnm_tests PRIVATE /W4 /permissive-)
else()
  target_compile_options(dg_ps4_gnm_tests PRIVATE -Wall -Wextra -Wpedantic)
endif()

add_test(NAME ps4_gnm_backend_host COMMAND dg_ps4_gnm_tests)

# Task s10: unified PS4 video presenter driven through the host software
# renderer. Exercises configure/upload (RGBA8/YUV420p/NV12), aspect-fit draw,
# overlay callback, pacing/audio/wall clock priority, lifecycle and report.
add_executable(dg_ps4_video_presenter_tests test_ps4_video_presenter.cpp)
target_link_libraries(dg_ps4_video_presenter_tests PRIVATE dg_render dg_video)
if(MSVC)
  target_compile_options(dg_ps4_video_presenter_tests PRIVATE /W4 /permissive-)
else()
  target_compile_options(dg_ps4_video_presenter_tests PRIVATE -Wall -Wextra -Wpedantic)
endif()

add_test(NAME ps4_video_presenter_host COMMAND dg_ps4_video_presenter_tests)

# Task p34: randomized bit-exact parity test for the optimized software
# rasterizer against a scalar reference implementation.
add_executable(dg_software_backend_parity_tests test_software_backend_parity.cpp)
target_link_libraries(dg_software_backend_parity_tests PRIVATE dg_render)
if(MSVC)
  target_compile_options(dg_software_backend_parity_tests PRIVATE /W4 /permissive-)
else()
  target_compile_options(dg_software_backend_parity_tests PRIVATE -Wall -Wextra -Wpedantic)
endif()

add_test(NAME software_backend_parity_host COMMAND dg_software_backend_parity_tests)

# Task p23: GNM 3D scene plan + sink emission layer (host-testable part of the
# PS4 GNM 3D renderer in src/render/ps4/gnm_scene3d.cpp).
add_executable(dg_gnm_scene3d_tests test_gnm_scene3d.cpp)
target_link_libraries(dg_gnm_scene3d_tests PRIVATE dg_scene3d)
if(MSVC)
  target_compile_options(dg_gnm_scene3d_tests PRIVATE /W4 /permissive-)
else()
  target_compile_options(dg_gnm_scene3d_tests PRIVATE -Wall -Wextra -Wpedantic)
endif()

add_test(NAME gnm_scene3d_host COMMAND dg_gnm_scene3d_tests)
