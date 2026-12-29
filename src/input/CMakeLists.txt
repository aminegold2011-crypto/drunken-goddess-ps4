set(DG_INPUT_PS4_TARGET OFF)
if(DG_TARGET_PS4 OR
   CMAKE_SYSTEM_NAME STREQUAL "Orbis" OR
   CMAKE_SYSTEM_NAME STREQUAL "PS4" OR
   DG_PLATFORM_TARGET STREQUAL "ps4")
  set(DG_INPUT_PS4_TARGET ON)
endif()

set(_dg_input_sources
  actions.cpp
  deadzone.cpp
  input_manager.cpp
  mappings.cpp
  ps4_input_core.cpp
  ps4_pad_hook.cpp
  raw_input.cpp
  scripted_backend.cpp
)
add_library(dg::input ALIAS dg_input)

# The shared core above is portable and always built. The OpenOrbis scePad
# implementation (ps4_input.cpp) includes <orbis/Pad.h> and is selected only
# when targeting PS4; host builds/tests compile it separately against
# tests/input/fake_orbis/orbis/Pad.h.
option(DG_INPUT_BUILD_PS4_SCE_PAD
       "Build the PS4 OpenOrbis scePad backend source (auto on PS4 targets)"
       ${DG_INPUT_PS4_TARGET})
if(DG_INPUT_BUILD_PS4_SCE_PAD)
  list(APPEND _dg_input_sources ps4_input.cpp)
endif()

add_library(dg_input STATIC ${_dg_input_sources})

target_include_directories(dg_input PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/..>
  $<INSTALL_INTERFACE:src>
)

target_compile_features(dg_input PUBLIC cxx_std_17)

if(DG_INPUT_BUILD_PS4_SCE_PAD)
  target_compile_definitions(dg_input PUBLIC DG_INPUT_PS4_SCE_PAD=1)
  # OpenOrbis samples/input/Makefile links the pad API with -lScePad.
  target_link_libraries(dg_input PUBLIC ScePad)
endif()

if(MSVC)
  target_compile_options(dg_input PRIVATE /W4 /utf-8)
else()
  target_compile_options(dg_input PRIVATE -Wall -Wextra -Wpedantic)
endif()
