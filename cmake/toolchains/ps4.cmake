# Preliminary OpenOrbis / ps4-kit toolchain hook for Drunken Goddess Reflux.
#
# STATUS: integration hook only. It has NOT been validated against a live PS4
# SDK in the d01 workspace (no PS4 toolchain is installed on the Windows host).
# Tasks c01/c03 select and verify the real toolchain; update the compiler
# flags/sysroot/linker parameters below when that evidence lands.
#
# Usage:
#   cmake -S . -B build/ps4 \
#         -DCMAKE_TOOLCHAIN_FILE=cmake/toolchains/ps4.cmake \
#         -DPS4_TOOLCHAIN=C:/path/to/OO_PS4_TOOLCHAIN
# or set the OO_PS4_TOOLCHAIN environment variable.
#
# OpenOrbis layout assumed here (public repository layout):
#   <root>/bin/{windows,linux,macos}/clang[++], llvm-ar, ld.lld
#   <root>/include, <root>/lib

set(CMAKE_SYSTEM_NAME Orbis)
set(CMAKE_SYSTEM_PROCESSOR x86_64)
set(CMAKE_CROSSCOMPILING ON)
set(CMAKE_C_COMPILER_WORKS 1)
set(CMAKE_CXX_COMPILER_WORKS 1)

set(DG_TARGET_PS4 ON CACHE BOOL "Target Sony PS4" FORCE)
set(DG_BUILD_TESTS OFF CACHE BOOL "Host CTest tests are disabled for PS4 builds" FORCE)

if(DEFINED ENV{OO_PS4_TOOLCHAIN})
  set(_ps4_default_toolchain "$ENV{OO_PS4_TOOLCHAIN}")
else()
  set(_ps4_default_toolchain "")
endif()
set(PS4_TOOLCHAIN "${_ps4_default_toolchain}" CACHE PATH
  "Root of the OpenOrbis PS4 toolchain (OO_PS4_TOOLCHAIN)")
if(PS4_TOOLCHAIN)
  file(TO_CMAKE_PATH "${PS4_TOOLCHAIN}" PS4_TOOLCHAIN)
endif()
if(NOT PS4_TOOLCHAIN)
  message(FATAL_ERROR
    "PS4 build requested but no toolchain root was given. Set OO_PS4_TOOLCHAIN "
    "or pass -DPS4_TOOLCHAIN=<path> (see tasks c01/c03 for the verified SDK).")
endif()
if(NOT EXISTS "${PS4_TOOLCHAIN}")
  message(FATAL_ERROR "PS4_TOOLCHAIN does not exist: ${PS4_TOOLCHAIN}")
endif()

if(CMAKE_HOST_WIN32)
  set(_ps4_bin_candidates "${PS4_TOOLCHAIN}/bin/windows" "${PS4_TOOLCHAIN}/bin")
elseif(CMAKE_HOST_APPLE)
  set(_ps4_bin_candidates "${PS4_TOOLCHAIN}/bin/macos" "${PS4_TOOLCHAIN}/bin")
else()
  set(_ps4_bin_candidates "${PS4_TOOLCHAIN}/bin/linux" "${PS4_TOOLCHAIN}/bin")
endif()

set(PS4_TOOLCHAIN_BIN "")
foreach(_ps4_candidate IN LISTS _ps4_bin_candidates)
  if(EXISTS "${_ps4_candidate}/clang" OR EXISTS "${_ps4_candidate}/clang.exe")
    set(PS4_TOOLCHAIN_BIN "${_ps4_candidate}")
    break()
  endif()
endforeach()
if(NOT PS4_TOOLCHAIN_BIN)
  message(FATAL_ERROR
    "Could not find clang under ${PS4_TOOLCHAIN}/bin. Checked: ${_ps4_bin_candidates}")
endif()
message(STATUS "PS4 toolchain binaries: ${PS4_TOOLCHAIN_BIN}")

find_program(PS4_CLANG NAMES clang clang.exe PATHS "${PS4_TOOLCHAIN_BIN}" NO_DEFAULT_PATH REQUIRED)
find_program(PS4_CLANGXX NAMES clang++ clang++.exe PATHS "${PS4_TOOLCHAIN_BIN}" NO_DEFAULT_PATH REQUIRED)
find_program(PS4_AR NAMES llvm-ar llvm-ar.exe PATHS "${PS4_TOOLCHAIN_BIN}" NO_DEFAULT_PATH REQUIRED)
find_program(PS4_LD NAMES ld.lld ld.lld.exe PATHS "${PS4_TOOLCHAIN_BIN}" NO_DEFAULT_PATH REQUIRED)

set(CMAKE_C_COMPILER "${PS4_CLANG}")
set(CMAKE_CXX_COMPILER "${PS4_CLANGXX}")
set(CMAKE_AR "${PS4_AR}" CACHE FILEPATH "PS4 archiver" FORCE)
set(CMAKE_LINKER "${PS4_LD}" CACHE FILEPATH "PS4 linker" FORCE)

# Target triple used by public OpenOrbis samples. Override if the verified
# toolchain from c01/c03 reports a different triple.
set(PS4_TARGET_TRIPLE "x86_64-pc-freebsd12" CACHE STRING "Clang target triple for PS4")
if(PS4_TARGET_TRIPLE)
  set(CMAKE_C_COMPILER_TARGET "${PS4_TARGET_TRIPLE}")
  set(CMAKE_CXX_COMPILER_TARGET "${PS4_TARGET_TRIPLE}")
endif()

# Exact include/sysroot and SDK library flags are intentionally left to the
# toolchain evaluation tasks; extra flags can be injected without editing this
# file.
set(PS4_EXTRA_CXX_FLAGS "" CACHE STRING "Extra compiler flags for PS4 builds")
if(PS4_EXTRA_CXX_FLAGS)
  set(CMAKE_CXX_FLAGS_INIT "${PS4_EXTRA_CXX_FLAGS}")
endif()

# Root CMake consumes these optional hooks when targeting PS4.
set(PS4_LINKER_SCRIPT "" CACHE FILEPATH "Optional PS4 linker script passed as -Wl,-T,<file>")
set(PS4_EXTRA_LINK_LIBRARIES "" CACHE STRING "Optional PS4 SDK libraries appended to the executable link")

# Keep host tools (CMake, scripts) resolvable while cross-compiling.
set(CMAKE_FIND_ROOT_PATH "${PS4_TOOLCHAIN}")
set(CMAKE_FIND_ROOT_PATH_MODE_PROGRAM NEVER)
set(CMAKE_FIND_ROOT_PATH_MODE_LIBRARY ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_INCLUDE ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_PACKAGE ONLY)
