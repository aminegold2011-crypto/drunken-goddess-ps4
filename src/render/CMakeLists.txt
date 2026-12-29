add_library(dg_render STATIC
  renderer.cpp
  image_io.cpp
  null_backend.cpp
  software_backend.cpp
  ps4/ps4_gcm_hooks.cpp
  ps4/ps4_vulkan_hooks.cpp
)

target_include_directories(dg_render PUBLIC
  ${CMAKE_CURRENT_SOURCE_DIR}/..
)

target_compile_features(dg_render PUBLIC cxx_std_17)

if(MSVC)
  target_compile_options(dg_render PRIVATE /W4 /permissive-)
else()
  target_compile_options(dg_render PRIVATE -Wall -Wextra -Wpedantic)
endif()
