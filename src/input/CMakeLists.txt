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
  ps4_input_integration.cpp
  ps4_pad_hook.cpp
  ps4_user_service.cpp
  raw_input.cpp
  scripted_backend.cpp
  uinav_repeat.cpp
)

# The shared core above is portable and always built. The OpenOrbis PS4 glue
# (ps4_input.cpp, ps4_user_service_sce.cpp, ps4_runtime_input_sce.cpp) includes
# <orbis/Pad.h> / <orbis/UserService.h> and is selected only when targeting
# PS4; host tests compile those translation units separately against
# tests/input/fake_orbis and the fake libScePad/libSceUserService sources.
option(DG_INPUT_BUILD_PS4_SCE_PAD
       "Build the PS4 OpenOrbis scePad/sceUserService backend and runtime glue (auto on PS4 targets)"
       ${DG_INPUT_PS4_TARGET})
if(DG_INPUT_BUILD_PS4_SCE_PAD)
  list(APPEND _dg_input_sources
    ps4_input.cpp
    ps4_user_service_sce.cpp
    ps4_runtime_input_sce.cpp
  )
endif()

add_library(dg_input STATIC ${_dg_input_sources})
add_library(dg::input ALIAS dg_input)

target_include_directories(dg_input PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/..>
  $<INSTALL_INTERFACE:src>
)

target_compile_features(dg_input PUBLIC cxx_std_17)

if(DG_INPUT_BUILD_PS4_SCE_PAD)
  target_compile_definitions(dg_input PUBLIC DG_INPUT_PS4_SCE_PAD=1)
  # OpenOrbis samples/input/Makefile links -lScePad -lSceUserService.
  target_link_libraries(dg_input PUBLIC ScePad SceUserService)
endif()

if(MSVC)
  target_compile_options(dg_input PRIVATE /W4 /utf-8)
else()
  target_compile_options(dg_input PRIVATE -Wall -Wextra -Wpedantic)
endif()
