cmake_minimum_required(VERSION 3.16)

# PS4 AudioOut smoke (task p64).
#
# One executable target, dg_ps4_audio_smoke:
#   * Host builds compile smoke_host.cpp: deterministic real-asset host scenario
#     through CueController + WavAssetProvider -> Ps4AudioRuntime audio thread ->
#     Ps4AudioOutBackend blocking fake device. --selftest falls back to a clearly
#     labelled synthetic provider when the staged real WAVs are absent.
#   * PS4 builds (DG_TARGET_PS4 / Orbis toolchain) compile smoke_ps4.cpp: real
#     libSceAudioOut MAIN port path with the staged real WAVs under
#     /app0/assets/audio. OpenOrbis does not predefine __ORBIS__ for the
#     x86_64-pc-freebsd12-elf triple; dg_audio defines it PUBLIC, and the
#     toolchain's -D__ORBIS__ / -D__PS4__ flags also cover this target.
set(_dg_audio_smoke_ps4_target OFF)
if(DG_TARGET_PS4 OR CMAKE_SYSTEM_NAME STREQUAL "Orbis" OR CMAKE_SYSTEM_NAME STREQUAL "PS4")
  set(_dg_audio_smoke_ps4_target ON)
endif()

set(_dg_audio_smoke_sources
  src/smoke_main.cpp
  src/smoke_scenario.cpp
  src/wav_asset_provider.cpp
)
if(_dg_audio_smoke_ps4_target)
  list(APPEND _dg_audio_smoke_sources src/smoke_ps4.cpp)
else()
  list(APPEND _dg_audio_smoke_sources src/smoke_host.cpp)
endif()

add_executable(dg_ps4_audio_smoke ${_dg_audio_smoke_sources})

target_include_directories(dg_ps4_audio_smoke PRIVATE
  "${CMAKE_CURRENT_SOURCE_DIR}/include"
  "${CMAKE_CURRENT_SOURCE_DIR}/src"
)
target_compile_features(dg_ps4_audio_smoke PRIVATE cxx_std_17)
set_target_properties(dg_ps4_audio_smoke PROPERTIES
  CXX_EXTENSIONS OFF
  POSITION_INDEPENDENT_CODE ON
)
target_link_libraries(dg_ps4_audio_smoke PRIVATE
  dg_audio
  dg_warnings
)

if(WIN32)
  target_compile_definitions(dg_ps4_audio_smoke PRIVATE _CRT_SECURE_NO_WARNINGS)
endif()

if(_dg_audio_smoke_ps4_target)
  target_compile_definitions(dg_ps4_audio_smoke PRIVATE _DEFAULT_SOURCE=1)
  if(OPENORBIS_INCLUDE_DIR)
    target_include_directories(dg_ps4_audio_smoke PRIVATE "${OPENORBIS_INCLUDE_DIR}")
  endif()
  target_link_libraries(dg_ps4_audio_smoke PRIVATE kernel)
  if(DEFINED PS4_LINKER_SCRIPT AND PS4_LINKER_SCRIPT)
    target_link_options(dg_ps4_audio_smoke PRIVATE "-Wl,-T,${PS4_LINKER_SCRIPT}")
  endif()
  if(DEFINED PS4_EXTRA_LINK_LIBRARIES AND PS4_EXTRA_LINK_LIBRARIES)
    target_link_libraries(dg_ps4_audio_smoke PRIVATE ${PS4_EXTRA_LINK_LIBRARIES})
  endif()
else()
  find_package(Threads REQUIRED)
  target_link_libraries(dg_ps4_audio_smoke PRIVATE Threads::Threads)
  install(TARGETS dg_ps4_audio_smoke RUNTIME DESTINATION bin)

  if(DG_BUILD_TESTS)
    # Host check: real manifest validation + metadata-only (synthetic) scenario
    # when no staged real WAVs exist at the given build-dir path. When the real
    # assets are staged under <binary_dir>/audio_smoke_assets it runs the real
    # scenario instead.
    add_test(NAME dg_ps4_audio_smoke_selftest
      COMMAND dg_ps4_audio_smoke
        --selftest
        --manifest "${CMAKE_SOURCE_DIR}/data/audio/audio_cue_manifest.json"
        --assets-dir "${CMAKE_BINARY_DIR}/audio_smoke_assets"
        --out "${CMAKE_CURRENT_BINARY_DIR}/selftest_output"
    )
  endif()
endif()
