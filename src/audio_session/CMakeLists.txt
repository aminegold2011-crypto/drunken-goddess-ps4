cmake_minimum_required(VERSION 3.16)

# p26: PS4 audio session (wave 5).
#
# dg_audio_session wires the r20 AudioService (CueManifest + AudioCatalog +
# mounted AssetRegistry packs -> CueController -> Mixer) into the s11
# Ps4AudioRuntime output loop (48 kHz S16 stereo AudioOut thread / host blocking
# fake device), adds the r09 AudioMasterClock + VideoAudioClockBridge for A/V
# sync, a cue-table expansion/sequence driver and device_run evidence markers.
#
# Requires the root build subdirectories dg_audio_service (src/audio),
# dg_avsync (src/avsync), dgpack, dg_text and dg::platform to have been added
# before this directory. Defined only when dg_audio_service exists (root build).

if(NOT TARGET dg_audio_service)
  message(STATUS "dg_audio_session skipped: dg_audio_service target not defined")
  return()
endif()

add_library(dg_audio_session STATIC
  src/ps4_audio_session.cpp
)
add_library(dg::audio_session ALIAS dg_audio_session)
target_include_directories(dg_audio_session PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include>
)
target_compile_features(dg_audio_session PUBLIC cxx_std_17)
set_target_properties(dg_audio_session PROPERTIES CXX_EXTENSIONS OFF)
target_link_libraries(dg_audio_session
  PUBLIC
    dg_audio_service
    dg_audio
    dg_avsync
    dgpack
    dg_text
    dg::platform
  PRIVATE
    dg_warnings
)

# dg_audio_smoke: cue-sequence smoke over the fixture or the real uniform720
# bundle audio packs. Emits device_run markers in device mode and `audio_smoke:`
# lines only in --offline mode. Built for host and PS4.
set(DG_AUDIO_SESSION_FIXTURE_DIR "${CMAKE_CURRENT_BINARY_DIR}/audio_service_fixture")
set(DG_AUDIO_SESSION_CUE_MANIFEST_PATH
    "${CMAKE_CURRENT_SOURCE_DIR}/../../data/audio/audio_cue_manifest.json")
set(DG_AUDIO_SESSION_CATALOG_PATH
    "${CMAKE_CURRENT_SOURCE_DIR}/../../data/audio/audio_catalog.json")

find_package(Python3 COMPONENTS Interpreter QUIET)
if(Python3_Interpreter_FOUND)
  set(_dg_audio_session_fixture_stamp "${DG_AUDIO_SESSION_FIXTURE_DIR}/.stamp")
  add_custom_command(
    OUTPUT "${_dg_audio_session_fixture_stamp}"
    COMMAND "${Python3_EXECUTABLE}"
            "${CMAKE_CURRENT_SOURCE_DIR}/../../tests/audio/make_audio_service_fixture.py"
            --out-dir "${DG_AUDIO_SESSION_FIXTURE_DIR}" --quiet
    COMMAND "${CMAKE_COMMAND}" -E touch "${_dg_audio_session_fixture_stamp}"
    DEPENDS
      "${CMAKE_CURRENT_SOURCE_DIR}/../../tests/audio/make_audio_service_fixture.py"
      "${CMAKE_CURRENT_SOURCE_DIR}/../../tools/assets/build_manifest.py"
      "${CMAKE_CURRENT_SOURCE_DIR}/../../tools/audio/build_audio_catalog.py"
      "${CMAKE_CURRENT_SOURCE_DIR}/../../data/audio/audio_cue_manifest.json"
    COMMENT "Generating p26 synthetic audio session fixture (build dir only)"
    VERBATIM
  )
  add_custom_target(dg_audio_session_fixture ALL
    DEPENDS "${_dg_audio_session_fixture_stamp}")
endif()

add_executable(dg_audio_smoke smoke/audio_smoke.cpp)
target_link_libraries(dg_audio_smoke PRIVATE dg_audio_session dg_warnings)
target_compile_features(dg_audio_smoke PRIVATE cxx_std_17)
set_target_properties(dg_audio_smoke PROPERTIES CXX_EXTENSIONS OFF)
target_compile_definitions(dg_audio_smoke PRIVATE
  DG_AUDIO_SESSION_FIXTURE_DIR="${DG_AUDIO_SESSION_FIXTURE_DIR}"
  DG_AUDIO_CUE_MANIFEST_PATH="${DG_AUDIO_SESSION_CUE_MANIFEST_PATH}"
  DG_AUDIO_CATALOG_PATH="${DG_AUDIO_SESSION_CATALOG_PATH}"
)
if(TARGET dg_audio_session_fixture)
  add_dependencies(dg_audio_smoke dg_audio_session_fixture)
endif()
if(WIN32)
  target_compile_definitions(dg_audio_smoke PRIVATE _CRT_SECURE_NO_WARNINGS)
endif()

if(DG_BUILD_TESTS AND NOT DG_TARGET_PS4 AND NOT CMAKE_SYSTEM_NAME STREQUAL "Orbis")
  add_executable(dg_audio_session_tests tests/test_audio_session.cpp)
  target_link_libraries(dg_audio_session_tests
    PRIVATE dg_audio_session dg_audio_service dg_audio dg_avsync dgpack dg_text dg::platform dg_warnings)
  target_compile_features(dg_audio_session_tests PRIVATE cxx_std_17)
  set_target_properties(dg_audio_session_tests PROPERTIES CXX_EXTENSIONS OFF)
  target_compile_definitions(dg_audio_session_tests PRIVATE
    DG_AUDIO_SESSION_FIXTURE_DIR="${DG_AUDIO_SESSION_FIXTURE_DIR}"
    DG_AUDIO_CUE_MANIFEST_PATH="${DG_AUDIO_SESSION_CUE_MANIFEST_PATH}"
    DG_AUDIO_CATALOG_PATH="${DG_AUDIO_SESSION_CATALOG_PATH}"
  )
  if(TARGET dg_audio_session_fixture)
    add_dependencies(dg_audio_session_tests dg_audio_session_fixture)
  endif()
  if(WIN32)
    target_compile_definitions(dg_audio_session_tests PRIVATE _CRT_SECURE_NO_WARNINGS)
  endif()
  add_test(NAME dg_audio_session_tests COMMAND dg_audio_session_tests)
  if(TARGET dg_audio_session_fixture)
    add_test(NAME dg_audio_smoke_fixture
      COMMAND dg_audio_smoke --fixture-dir "${DG_AUDIO_SESSION_FIXTURE_DIR}"
                             --blocks 32 --log-file "${CMAKE_CURRENT_BINARY_DIR}/smoke_fixture.log")
    add_test(NAME dg_audio_smoke_fixture_offline
      COMMAND dg_audio_smoke --fixture-dir "${DG_AUDIO_SESSION_FIXTURE_DIR}"
                             --offline --blocks 32 --log-file "${CMAKE_CURRENT_BINARY_DIR}/smoke_fixture_offline.log")
  endif()
endif()
