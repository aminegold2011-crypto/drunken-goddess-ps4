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

# Task p24: PS4 GNM texture planner/tiling/swizzle/descriptor host tests.
if(NOT TARGET dg_ps4_gnm_texture_tests)
  add_executable(dg_ps4_gnm_texture_tests test_ps4_gnm_texture.cpp)
  target_link_libraries(dg_ps4_gnm_texture_tests PRIVATE dg_render)
  target_compile_definitions(dg_ps4_gnm_texture_tests PRIVATE
    DG_TEXTURE_GOLDEN_FILE="${CMAKE_CURRENT_SOURCE_DIR}/fixtures/ps4_gnm_texture_golden.tsv"
  )
  if(MSVC)
    target_compile_options(dg_ps4_gnm_texture_tests PRIVATE /W4 /permissive-)
  else()
    target_compile_options(dg_ps4_gnm_texture_tests PRIVATE -Wall -Wextra -Wpedantic)
  endif()
  add_test(NAME ps4_gnm_texture_host COMMAND dg_ps4_gnm_texture_tests)

  # The corpus validator compiles the planner with a host g++/clang++ on the
  # fly, so register it on non-MSVC builds when Python 3 is available.
  if(NOT MSVC)
    find_package(Python3 COMPONENTS Interpreter QUIET)
    if(Python3_Interpreter_FOUND)
      add_test(
        NAME ps4_texture_corpus_host
        COMMAND ${Python3_EXECUTABLE}
                ${CMAKE_CURRENT_SOURCE_DIR}/../../tools/ps4/validate_texture_corpus.py
                --fragment ${CMAKE_CURRENT_SOURCE_DIR}/../../analysis/textures/texture_fragment.json
                --check ${CMAKE_CURRENT_SOURCE_DIR}/fixtures/ps4_texture_corpus_summary.json
                --work-dir ${CMAKE_CURRENT_BINARY_DIR}/ps4_texture_corpus_work
      )
    endif()
  endif()
endif()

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
