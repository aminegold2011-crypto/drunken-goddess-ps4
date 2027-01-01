cmake_minimum_required(VERSION 3.16)

# r01 integrated vertical slice runtime: links every core library
# (d02 platform, d03 dgpack, d04 render, d06 audio, d07 input, d08 state,
# d09 save, d11 video) into a deterministic host/headless executable.
add_library(dg_slice STATIC
  vertical_slice.cpp
  golden.cpp
)
add_library(dg::slice ALIAS dg_slice)

target_include_directories(dg_slice PUBLIC
  "${CMAKE_CURRENT_SOURCE_DIR}/.."
)
target_compile_features(dg_slice PUBLIC cxx_std_17)
set_target_properties(dg_slice PROPERTIES CXX_EXTENSIONS OFF)

target_link_libraries(dg_slice
  PUBLIC
    dg_core_state
    dg_platform
    dgpack
    dg_render
    dg_audio
    dg_input
    dg_save
    dg_video
  PRIVATE
    dg_warnings
)

add_executable(dg_vertical_slice slice_main.cpp)
target_link_libraries(dg_vertical_slice PRIVATE dg_slice)
target_compile_features(dg_vertical_slice PRIVATE cxx_std_17)

if(DG_TARGET_PS4)
  # PS4 integration hooks (mirrors drunken_goddess in src/CMakeLists.txt).
  if(DEFINED PS4_LINKER_SCRIPT AND PS4_LINKER_SCRIPT)
    target_link_options(dg_vertical_slice PRIVATE "-Wl,-T,${PS4_LINKER_SCRIPT}")
  endif()
  if(DEFINED PS4_EXTRA_LINK_LIBRARIES AND PS4_EXTRA_LINK_LIBRARIES)
    target_link_libraries(dg_vertical_slice PRIVATE ${PS4_EXTRA_LINK_LIBRARIES})
  endif()
else()
  install(TARGETS dg_vertical_slice RUNTIME DESTINATION bin)
endif()
