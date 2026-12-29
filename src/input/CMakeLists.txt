add_library(dg_input STATIC
  actions.cpp
  deadzone.cpp
  input_manager.cpp
  mappings.cpp
  ps4_pad_hook.cpp
  raw_input.cpp
  scripted_backend.cpp
)
add_library(dg::input ALIAS dg_input)

target_include_directories(dg_input PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/..>
  $<INSTALL_INTERFACE:src>
)

target_compile_features(dg_input PUBLIC cxx_std_17)

if(MSVC)
  target_compile_options(dg_input PRIVATE /W4 /utf-8)
else()
  target_compile_options(dg_input PRIVATE -Wall -Wextra -Wpedantic)
endif()
