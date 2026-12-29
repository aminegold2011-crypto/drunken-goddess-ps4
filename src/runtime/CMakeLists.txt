add_library(dg_runtime STATIC
  sha256.cpp
  video_catalog.cpp
  video_manifest.cpp
  video_service.cpp
  ps4_video_presentation.cpp
  av_runtime.cpp
  av_loop_adapter.cpp
)
add_library(dg::runtime ALIAS dg_runtime)

target_include_directories(dg_runtime PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_compile_features(dg_runtime PUBLIC cxx_std_17)
set_target_properties(dg_runtime PROPERTIES CXX_EXTENSIONS OFF)

if(TARGET dg_text)
  set(_dg_runtime_text_target dg_text)
elseif(TARGET dg::text)
  set(_dg_runtime_text_target dg::text)
else()
  message(FATAL_ERROR "dg_runtime requires dg_text (define/add it before add_subdirectory(src/runtime))")
endif()

target_link_libraries(dg_runtime
  PUBLIC dg_avsync dg_video dg_render ${_dg_runtime_text_target}
)

if(MSVC)
  target_compile_options(dg_runtime PRIVATE /W4 /permissive- /utf-8 /Zc:__cplusplus)
else()
  target_compile_options(dg_runtime PRIVATE -Wall -Wextra -Wpedantic)
endif()
