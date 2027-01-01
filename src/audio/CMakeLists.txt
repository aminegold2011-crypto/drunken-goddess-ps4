cmake_minimum_required(VERSION 3.16)

if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(dg_audio LANGUAGES CXX)
  set(DG_AUDIO_TESTS_DEFAULT ON)
else()
  set(DG_AUDIO_TESTS_DEFAULT OFF)
endif()

option(DG_AUDIO_BUILD_TESTS "Build dg_audio host tests" ${DG_AUDIO_TESTS_DEFAULT})
option(DG_AUDIO_ENABLE_PS4 "Force PS4 AudioOut backend source selection (__ORBIS__ path)" OFF)
set(OPENORBIS_INCLUDE_DIR "" CACHE PATH "OpenOrbis toolchain include/ directory (PS4 target only)")
set(OPENORBIS_LIB_DIR "" CACHE PATH "OpenOrbis toolchain lib/ directory (PS4 target only)")

# PS4 target detection (task s02). A PS4/OpenOrbis CMake toolchain sets
# CMAKE_SYSTEM_NAME=Orbis; the root CMakeLists also exposes DG_TARGET_PS4.
# DG_AUDIO_ENABLE_PS4 can force the PS4 source selection explicitly.
if(CMAKE_SYSTEM_NAME STREQUAL "Orbis" OR DG_TARGET_PS4 OR DG_AUDIO_ENABLE_PS4)
  set(DG_AUDIO_PS4_TARGET ON)
else()
  set(DG_AUDIO_PS4_TARGET OFF)
endif()
add_library(dg_audio STATIC
  src/audio_types.cpp
  src/audio_clip.cpp
  src/audio_stream.cpp
  src/mixer.cpp
  src/wav_io.cpp
  src/wav_backend.cpp
  ps4_audio_out_backend/ps4_audio_out.cpp
  ps4_audio_out_backend/ps4_audio_runtime.cpp
  src/cue_manifest.cpp
  src/cue_controller.cpp
)
add_library(dg::audio ALIAS dg_audio)
target_include_directories(dg_audio PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include>
)
target_compile_features(dg_audio PUBLIC cxx_std_17)
set_target_properties(dg_audio PROPERTIES CXX_EXTENSIONS OFF)

# PS4 AudioOut backend source selection:
#   Host build (default): ps4_audio_out.cpp compiles the deterministic fake
#     implementation and ps4_audio_out_fake.cpp supplies the S16 ring buffer and
#     FakePs4AudioOutDevice.
#   PS4 build: ps4_audio_out.cpp compiles the real OpenOrbis sceAudioOut calls
#     under __ORBIS__, the fake source is skipped, __ORBIS__ is defined (OpenOrbis
#     clang does not predefine it for x86_64-pc-freebsd12-elf), and the two
#     OpenOrbis stub libraries are linked as public dependencies.
if(DG_AUDIO_PS4_TARGET)
  # OpenOrbis's musl-derived libc headers hide POSIX declarations (nanosleep,
  # locale_t, ...) when strict `-std=c++17` sets __STRICT_ANSI__; _DEFAULT_SOURCE
  # keeps them visible with CXX_EXTENSIONS OFF.
  # __ORBIS__ must be PUBLIC: it changes the Ps4AudioOutBackend header layout
  # (std::thread member vs host fakeDevice_ member), so all consumers must see
  # the same branch. It is defined here because OpenOrbis clang does not
  # predefine it for x86_64-pc-freebsd12-elf.
  if(NOT CMAKE_CXX_FLAGS MATCHES "(^| )-D__ORBIS__(=| |$)")
    target_compile_definitions(dg_audio PUBLIC __ORBIS__=1)
  endif()
  target_compile_definitions(dg_audio PUBLIC _DEFAULT_SOURCE=1)
  if(OPENORBIS_INCLUDE_DIR)
    target_include_directories(dg_audio PRIVATE ${OPENORBIS_INCLUDE_DIR})
  endif()
  if(OPENORBIS_LIB_DIR)
    target_link_directories(dg_audio PUBLIC ${OPENORBIS_LIB_DIR})
  endif()
  target_link_libraries(dg_audio PUBLIC SceAudioOut SceUserService)
  # The OpenOrbis link.x layout builds a PIE ELF from static archives; objects
  # must be position-independent or ld.lld rejects R_X86_64_32* relocations.
  set_target_properties(dg_audio PROPERTIES POSITION_INDEPENDENT_CODE ON)
else()
  target_sources(dg_audio PRIVATE ps4_audio_out_backend/ps4_audio_out_fake.cpp)
endif()

if(MSVC)
  target_compile_options(dg_audio PRIVATE /W4 /permissive-)
else()
  target_compile_options(dg_audio PRIVATE -Wall -Wextra -Wpedantic)
endif()
if(WIN32)
  target_compile_definitions(dg_audio PRIVATE _CRT_SECURE_NO_WARNINGS)
endif()

# Runtime audio service (task r20): AudioCatalog + AssetRegistry-backed cue
# asset provider + AudioService over dg_audio / dgpack / dg_text. Built when
# the sibling runtime libraries are available (root build); the standalone
# src/audio project still builds dg_audio and its original tests.
if(TARGET dgpack AND TARGET dg_text)
  add_library(dg_audio_service STATIC
    src/audio_catalog.cpp
    src/asset_registry_audio_provider.cpp
    src/audio_service.cpp
  )
  add_library(dg::audio_service ALIAS dg_audio_service)
  target_link_libraries(dg_audio_service PUBLIC dg_audio dgpack dg_text)
  target_include_directories(dg_audio_service PUBLIC
    $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
    $<INSTALL_INTERFACE:include>
  )
  target_compile_features(dg_audio_service PUBLIC cxx_std_17)
  set_target_properties(dg_audio_service PROPERTIES CXX_EXTENSIONS OFF)
  if(MSVC)
    target_compile_options(dg_audio_service PRIVATE /W4 /permissive-)
  else()
    target_compile_options(dg_audio_service PRIVATE -Wall -Wextra -Wpedantic)
  endif()
  if(WIN32)
    target_compile_definitions(dg_audio_service PRIVATE _CRT_SECURE_NO_WARNINGS)
  endif()
endif()

if(DG_AUDIO_BUILD_TESTS AND (CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR OR DG_BUILD_TESTS))
  if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
    enable_testing()
  endif()
  add_executable(dg_audio_tests tests/test_audio.cpp)
  target_link_libraries(dg_audio_tests PRIVATE dg_audio)
  target_compile_features(dg_audio_tests PRIVATE cxx_std_17)
  set_target_properties(dg_audio_tests PROPERTIES CXX_EXTENSIONS OFF)
  if(MSVC)
    target_compile_options(dg_audio_tests PRIVATE /W4 /permissive-)
  else()
    target_compile_options(dg_audio_tests PRIVATE -Wall -Wextra -Wpedantic)
  endif()
  if(WIN32)
    target_compile_definitions(dg_audio_tests PRIVATE _CRT_SECURE_NO_WARNINGS)
  endif()
  add_test(NAME dg_audio_tests
    COMMAND dg_audio_tests --out-dir "${CMAKE_CURRENT_BINARY_DIR}/test_output")

  # Host-only deterministic PS4 AudioOut fake backend tests (task s02). On a PS4
  # target the real sceAudioOut path is cross-compiled and these host tests are
  # skipped (they #error if __ORBIS__ is defined).
  if(NOT DG_AUDIO_PS4_TARGET)
    add_executable(dg_ps4_audio_out_tests tests/test_ps4_audio_out.cpp)
    target_link_libraries(dg_ps4_audio_out_tests PRIVATE dg_audio)
    target_compile_features(dg_ps4_audio_out_tests PRIVATE cxx_std_17)
    set_target_properties(dg_ps4_audio_out_tests PROPERTIES CXX_EXTENSIONS OFF)
    if(MSVC)
      target_compile_options(dg_ps4_audio_out_tests PRIVATE /W4 /permissive-)
    else()
      target_compile_options(dg_ps4_audio_out_tests PRIVATE -Wall -Wextra -Wpedantic)
    endif()
    if(WIN32)
      target_compile_definitions(dg_ps4_audio_out_tests PRIVATE _CRT_SECURE_NO_WARNINGS)
    endif()
    add_test(NAME dg_ps4_audio_out_tests COMMAND dg_ps4_audio_out_tests)

    # Host runtime tests (task s11): dedicated audio thread against the blocking
    # mock device, SPSC command queue, Mixer/CueController integration, software
    # gain/mute, format negotiation, telemetry and media clock. Host-only: the
    # test source #errors under __ORBIS__.
    add_executable(dg_ps4_audio_runtime_tests tests/test_ps4_audio_runtime.cpp)
    target_link_libraries(dg_ps4_audio_runtime_tests PRIVATE dg_audio)
    target_compile_features(dg_ps4_audio_runtime_tests PRIVATE cxx_std_17)
    set_target_properties(dg_ps4_audio_runtime_tests PROPERTIES CXX_EXTENSIONS OFF)
    if(MSVC)
      target_compile_options(dg_ps4_audio_runtime_tests PRIVATE /W4 /permissive-)
    else()
      target_compile_options(dg_ps4_audio_runtime_tests PRIVATE -Wall -Wextra -Wpedantic)
    endif()
    if(WIN32)
      target_compile_definitions(dg_ps4_audio_runtime_tests PRIVATE _CRT_SECURE_NO_WARNINGS)
    endif()
    add_test(NAME dg_ps4_audio_runtime_tests COMMAND dg_ps4_audio_runtime_tests)
  endif()

  # Audio cue controller tests (task g05). The manifest path is baked in for
  # the CMake build; the test also searches relative fallbacks for manual runs.
  add_executable(dg_audio_cue_tests tests/test_cue_controller.cpp)
  target_link_libraries(dg_audio_cue_tests PRIVATE dg_audio)
  target_compile_features(dg_audio_cue_tests PRIVATE cxx_std_17)
  set_target_properties(dg_audio_cue_tests PROPERTIES CXX_EXTENSIONS OFF)
  target_compile_definitions(dg_audio_cue_tests PRIVATE
    DG_AUDIO_CUE_MANIFEST_PATH="${CMAKE_CURRENT_SOURCE_DIR}/../../data/audio/audio_cue_manifest.json"
  )
  if(MSVC)
    target_compile_options(dg_audio_cue_tests PRIVATE /W4 /permissive-)
  else()
    target_compile_options(dg_audio_cue_tests PRIVATE -Wall -Wextra -Wpedantic)
  endif()
  if(WIN32)
    target_compile_definitions(dg_audio_cue_tests PRIVATE _CRT_SECURE_NO_WARNINGS)
  endif()
  add_test(NAME dg_audio_cue_tests
    COMMAND dg_audio_cue_tests --out-dir "${CMAKE_CURRENT_BINARY_DIR}/test_output")

  # Runtime audio service host/offline-render tests (task r20). Build-dir
  # synthetic asset registry + manifest + catalog are generated by the real
  # tools; host-only because the fixture is generated with the host Python.
  if(TARGET dg_audio_service AND NOT DG_AUDIO_PS4_TARGET)
    set(DG_AUDIO_SERVICE_FIXTURE_DIR "${CMAKE_CURRENT_BINARY_DIR}/audio_service_fixture")
    add_executable(dg_audio_service_tests tests/test_audio_service.cpp)
    target_link_libraries(dg_audio_service_tests PRIVATE dg_audio_service dg_audio dgpack dg_text)
    target_compile_features(dg_audio_service_tests PRIVATE cxx_std_17)
    set_target_properties(dg_audio_service_tests PROPERTIES CXX_EXTENSIONS OFF)
    target_compile_definitions(dg_audio_service_tests PRIVATE
      DG_AUDIO_SERVICE_FIXTURE_DIR="${DG_AUDIO_SERVICE_FIXTURE_DIR}"
      DG_AUDIO_CUE_MANIFEST_PATH="${CMAKE_CURRENT_SOURCE_DIR}/../../data/audio/audio_cue_manifest.json"
      DG_AUDIO_CATALOG_PATH="${CMAKE_CURRENT_SOURCE_DIR}/../../data/audio/audio_catalog.json"
    )
    if(MSVC)
      target_compile_options(dg_audio_service_tests PRIVATE /W4 /permissive-)
    else()
      target_compile_options(dg_audio_service_tests PRIVATE -Wall -Wextra -Wpedantic)
    endif()
    if(WIN32)
      target_compile_definitions(dg_audio_service_tests PRIVATE _CRT_SECURE_NO_WARNINGS)
    endif()
    find_package(Python3 COMPONENTS Interpreter QUIET)
    if(Python3_Interpreter_FOUND)
      set(_dg_audio_service_fixture_stamp "${DG_AUDIO_SERVICE_FIXTURE_DIR}/.stamp")
      add_custom_command(
        OUTPUT "${_dg_audio_service_fixture_stamp}"
        COMMAND "${Python3_EXECUTABLE}"
                "${CMAKE_CURRENT_SOURCE_DIR}/../../tests/audio/make_audio_service_fixture.py"
                --out-dir "${DG_AUDIO_SERVICE_FIXTURE_DIR}" --quiet
        COMMAND "${CMAKE_COMMAND}" -E touch "${_dg_audio_service_fixture_stamp}"
        DEPENDS
          "${CMAKE_CURRENT_SOURCE_DIR}/../../tests/audio/make_audio_service_fixture.py"
          "${CMAKE_CURRENT_SOURCE_DIR}/../../tools/assets/build_manifest.py"
          "${CMAKE_CURRENT_SOURCE_DIR}/../../tools/audio/build_audio_catalog.py"
          "${CMAKE_CURRENT_SOURCE_DIR}/../../data/audio/audio_cue_manifest.json"
        COMMENT "Generating r20 synthetic audio service fixture (build dir only)"
        VERBATIM
      )
      add_custom_target(dg_audio_service_fixture ALL DEPENDS "${_dg_audio_service_fixture_stamp}")
      add_dependencies(dg_audio_service_tests dg_audio_service_fixture)
    endif()
    add_test(NAME dg_audio_service_tests
      COMMAND dg_audio_service_tests --fixture-dir "${DG_AUDIO_SERVICE_FIXTURE_DIR}")
  endif()
endif()
