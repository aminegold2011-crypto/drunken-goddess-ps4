cmake_minimum_required(VERSION 3.16)

# p65 PS4 input/save smoke payload.
#
# dg_ps4_input_save_smoke is a PS4-only executable that links the real
# OpenOrbis input glue (dg_input: ps4_input.cpp + ps4_user_service_sce.cpp +
# ps4_runtime_input_sce.cpp + ScePad/SceUserService) and the real
# dg_persistence/dg_save stack over the console save root. Host unit tests in
# tests/ps4_smoke compile the same ps4_input_save_smoke.cpp against
# tests/input/fake_orbis + fake scePad/sceUserService sources.
if(DG_TARGET_PS4)
  add_executable(dg_ps4_input_save_smoke
    ps4_input_save_smoke_main.cpp
    ps4_input_save_smoke.cpp
  )

  target_include_directories(dg_ps4_input_save_smoke PRIVATE
    "${CMAKE_CURRENT_SOURCE_DIR}/.."
  )
  target_compile_features(dg_ps4_input_save_smoke PRIVATE cxx_std_17)
  set_target_properties(dg_ps4_input_save_smoke PROPERTIES
    CXX_EXTENSIONS OFF
    POSITION_INDEPENDENT_CODE ON
  )

  target_link_libraries(dg_ps4_input_save_smoke PRIVATE
    dg_input
    dg_persistence
    dg_save
    dg_platform
    dg_warnings
  )

  # PS4 integration hooks (mirrors dg_ps4_probe in src/probe/CMakeLists.txt).
  if(DEFINED PS4_LINKER_SCRIPT AND PS4_LINKER_SCRIPT)
    target_link_options(dg_ps4_input_save_smoke PRIVATE "-Wl,-T,${PS4_LINKER_SCRIPT}")
  endif()
  if(DEFINED PS4_EXTRA_LINK_LIBRARIES AND PS4_EXTRA_LINK_LIBRARIES)
    target_link_libraries(dg_ps4_input_save_smoke PRIVATE ${PS4_EXTRA_LINK_LIBRARIES})
  endif()
endif()
