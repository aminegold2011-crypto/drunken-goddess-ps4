# OpenOrbis / ps4-kit cross toolchain for Drunken Goddess Reflux.
#
# Verified against the OpenOrbis v0.5.4 toolchain layout used by
# .github/workflows/build-ps4.yml (clang-18 + ld.lld-18 from the Linux host
# PATH, and OpenOrbis include/lib/link.x under OPENORBIS_ROOT), and against a
# local Windows OpenOrbis v0.5.4 extraction with clang/ld.lld from PATH.
#
# Usage:
#   cmake -S . -B build/ps4 \
#         -DCMAKE_TOOLCHAIN_FILE=cmake/toolchains/ps4.cmake \
#         -DPS4_TOOLCHAIN=/path/to/OpenOrbisToolchain
# OO_PS4_TOOLCHAIN or OPENORBIS_ROOT can be set in the environment instead of
# PS4_TOOLCHAIN.  The toolchain root must contain include/orbis/libkernel.h,
# lib/libc++.a, lib/libc.a, lib/libkernel.so and link.x.
#
# Compiler/linker selection:
#   The OpenOrbis release does not ship clang itself; the host must provide
#   clang/clang++/ld.lld (CI installs clang-18 and lld-18; the flags accept
#   unversioned or -18 tools).  The toolchain searches its own bin/ directory
#   first and then PATH.
#
# Flag derivation (matching OpenOrbis samples/hello_world/Makefile and
# ps4-kit's toolchain/env.sh):
#   compile: --target=x86_64-pc-freebsd12-elf -fPIC -funwind-tables
#            -D_GNU_SOURCE -D__PS4__ -D__ORBIS__ -D__OPENORBIS__
#            -isysroot <root> -isystem <root>/include/c++/v1 (C++)
#            -isystem <root>/include
#   link:    ld.lld <objects> -o <elf> -m elf_x86_64 -pie
#            --script=<root>/link.x --eh-frame-hdr -L<root>/lib
#            -lc -lkernel -lc++ <root>/lib/crt1.o
# The -D_GNU_SOURCE define is required because OpenOrbis's C headers hide
# POSIX declarations (nanosleep, locale_t, ...) under -std=c++XX's strict ANSI
# mode, which breaks libc++ headers such as <atomic>.

set(CMAKE_SYSTEM_NAME Orbis)
set(CMAKE_SYSTEM_PROCESSOR x86_64)
set(CMAKE_CROSSCOMPILING ON)
set(CMAKE_C_COMPILER_WORKS 1)
set(CMAKE_CXX_COMPILER_WORKS 1)

# Provide the minimal Platform/Orbis.cmake description (in cmake/modules) so
# CMake does not warn about an unknown system, and forward our cache variables
# to try_compile().
get_filename_component(_ps4_modules_dir "${CMAKE_CURRENT_LIST_DIR}/../modules" ABSOLUTE)
list(APPEND CMAKE_MODULE_PATH "${_ps4_modules_dir}")
list(APPEND CMAKE_TRY_COMPILE_PLATFORM_VARIABLES
  PS4_TOOLCHAIN PS4_TARGET_TRIPLE PS4_EXTRA_CXX_FLAGS
  PS4_LINKER_SCRIPT PS4_EXTRA_LINK_LIBRARIES)

set(DG_TARGET_PS4 ON CACHE BOOL "Target Sony PS4" FORCE)
set(DG_BUILD_TESTS OFF CACHE BOOL "Host CTest tests are disabled for PS4 builds" FORCE)

if(DEFINED ENV{OO_PS4_TOOLCHAIN} AND NOT "$ENV{OO_PS4_TOOLCHAIN}" STREQUAL "")
  set(_ps4_default_toolchain "$ENV{OO_PS4_TOOLCHAIN}")
elseif(DEFINED ENV{OPENORBIS_ROOT} AND NOT "$ENV{OPENORBIS_ROOT}" STREQUAL "")
  set(_ps4_default_toolchain "$ENV{OPENORBIS_ROOT}")
else()
  set(_ps4_default_toolchain "")
endif()
set(PS4_TOOLCHAIN "${_ps4_default_toolchain}" CACHE PATH
  "Root of the OpenOrbis PS4 toolchain (OO_PS4_TOOLCHAIN / OPENORBIS_ROOT)")
if(PS4_TOOLCHAIN)
  file(TO_CMAKE_PATH "${PS4_TOOLCHAIN}" PS4_TOOLCHAIN)
endif()
if(NOT PS4_TOOLCHAIN)
  message(FATAL_ERROR
    "PS4 build requested but no toolchain root was given. Set OO_PS4_TOOLCHAIN / "
    "OPENORBIS_ROOT or pass -DPS4_TOOLCHAIN=<path>.")
endif()
if(NOT EXISTS "${PS4_TOOLCHAIN}")
  message(FATAL_ERROR "PS4_TOOLCHAIN does not exist: ${PS4_TOOLCHAIN}")
endif()

foreach(_ps4_required IN ITEMS
    "include/orbis/libkernel.h"
    "lib/crt1.o"
    "lib/libc.a"
    "lib/libc++.a"
    "lib/libkernel.so"
    "link.x")
  if(NOT EXISTS "${PS4_TOOLCHAIN}/${_ps4_required}")
    message(FATAL_ERROR
      "PS4_TOOLCHAIN ${PS4_TOOLCHAIN} is missing ${_ps4_required}; "
      "it does not look like an extracted OpenOrbis toolchain.")
  endif()
endforeach()

if(CMAKE_HOST_WIN32)
  set(_ps4_host_bin "${PS4_TOOLCHAIN}/bin/windows")
elseif(CMAKE_HOST_APPLE)
  set(_ps4_host_bin "${PS4_TOOLCHAIN}/bin/macos")
else()
  set(_ps4_host_bin "${PS4_TOOLCHAIN}/bin/linux")
endif()
set(_ps4_bin_hints "${_ps4_host_bin}" "${PS4_TOOLCHAIN}/bin")

# Toolchain-local tools first (if bundled), then the host PATH.  Versioned
# names cover Ubuntu's clang-18/lld-18 packages used by CI.
find_program(PS4_CLANG NAMES clang clang.exe clang-18 clang-18.exe
  HINTS ${_ps4_bin_hints})
find_program(PS4_CLANGXX NAMES clang++ clang++.exe clang++-18 clang++-18.exe
  HINTS ${_ps4_bin_hints})
find_program(PS4_LD NAMES ld.lld ld.lld.exe ld.lld-18 ld.lld-18.exe
  HINTS ${_ps4_bin_hints})
find_program(PS4_AR NAMES llvm-ar llvm-ar.exe llvm-ar-18 llvm-ar-18.exe ar ar.exe
  HINTS ${_ps4_bin_hints})
find_program(PS4_RANLIB NAMES llvm-ranlib llvm-ranlib.exe llvm-ranlib-18
  llvm-ranlib-18.exe ranlib ranlib.exe
  HINTS ${_ps4_bin_hints})

foreach(_ps4_tool_var IN ITEMS PS4_CLANG PS4_CLANGXX PS4_LD PS4_AR)
  if(NOT ${_ps4_tool_var})
    message(FATAL_ERROR
      "${_ps4_tool_var} was not found under ${_ps4_bin_hints} or on PATH. "
      "Install clang/lld (CI: apt-get install clang-18 lld-18) or set -D${_ps4_tool_var}=<path>.")
  endif()
endforeach()
message(STATUS "PS4 toolchain root: ${PS4_TOOLCHAIN}")
message(STATUS "PS4 tools: clang=${PS4_CLANG} clang++=${PS4_CLANGXX} ld=${PS4_LD} ar=${PS4_AR}")

set(CMAKE_C_COMPILER "${PS4_CLANG}" CACHE FILEPATH "PS4 C compiler" FORCE)
set(CMAKE_CXX_COMPILER "${PS4_CLANGXX}" CACHE FILEPATH "PS4 C++ compiler" FORCE)
set(CMAKE_AR "${PS4_AR}" CACHE FILEPATH "PS4 archiver" FORCE)
if(PS4_RANLIB)
  set(CMAKE_RANLIB "${PS4_RANLIB}" CACHE FILEPATH "PS4 ranlib" FORCE)
endif()
set(CMAKE_LINKER "${PS4_LD}" CACHE FILEPATH "PS4 linker" FORCE)

set(PS4_TARGET_TRIPLE "x86_64-pc-freebsd12-elf" CACHE STRING "Clang target triple for PS4")
if(PS4_TARGET_TRIPLE)
  set(CMAKE_C_COMPILER_TARGET "${PS4_TARGET_TRIPLE}")
  set(CMAKE_CXX_COMPILER_TARGET "${PS4_TARGET_TRIPLE}")
endif()

# OpenOrbis's C headers hide POSIX declarations (nanosleep, locale_t, ...) when
# __STRICT_ANSI__ is set by -std=c++XX, which breaks libc++ headers such as
# <atomic>.  -D_GNU_SOURCE exposes them under strict standard modes as well;
# the target macros mirror ps4-kit's toolchain/env.sh.
set(_ps4_sysroot_flags "-isysroot \"${PS4_TOOLCHAIN}\"")
set(_ps4_target_defines "-D_GNU_SOURCE -D__PS4__ -D__ORBIS__ -D__OPENORBIS__")
set(CMAKE_C_FLAGS_INIT
  "-fPIC -funwind-tables ${_ps4_target_defines} ${_ps4_sysroot_flags} -isystem \"${PS4_TOOLCHAIN}/include\"")
# libc++ headers must come before the OpenOrbis C headers: libc++'s <cmath>
# and <cstring> wrappers include the C headers themselves (this mirrors the
# order used by ps4-kit's toolchain).
set(CMAKE_CXX_FLAGS_INIT
  "-fPIC -funwind-tables ${_ps4_target_defines} ${_ps4_sysroot_flags} -isystem \"${PS4_TOOLCHAIN}/include/c++/v1\" -isystem \"${PS4_TOOLCHAIN}/include\"")

# Link directly with ld.lld, like the OpenOrbis sample Makefiles: the clang
# driver has no PS4 sysroot defaults and would add host runtime libraries.
set(CMAKE_EXE_LINKER_FLAGS_INIT
  "-m elf_x86_64 -pie --script=${PS4_TOOLCHAIN}/link.x --eh-frame-hdr -L${PS4_TOOLCHAIN}/lib -lc -lkernel -lc++ ${PS4_TOOLCHAIN}/lib/crt1.o")
set(CMAKE_CXX_LINK_EXECUTABLE "<CMAKE_LINKER> <OBJECTS> -o <TARGET> <LINK_FLAGS> <LINK_LIBRARIES>")

# Extra flags can still be injected without editing this file.
set(PS4_EXTRA_CXX_FLAGS "" CACHE STRING "Extra compiler flags for PS4 builds")
if(PS4_EXTRA_CXX_FLAGS)
  string(APPEND CMAKE_CXX_FLAGS_INIT " ${PS4_EXTRA_CXX_FLAGS}")
endif()

# Root CMake consumes these optional hooks when targeting PS4.  The linker
# script is already applied above via CMAKE_EXE_LINKER_FLAGS_INIT; leave
# PS4_LINKER_SCRIPT empty unless a consumer passes raw ld.lld flags.
set(PS4_LINKER_SCRIPT "" CACHE FILEPATH "Optional extra PS4 linker script hook")
set(PS4_EXTRA_LINK_LIBRARIES "" CACHE STRING "Optional PS4 SDK libraries appended to the executable link")

# Keep host tools (CMake, scripts) resolvable while cross-compiling.
set(CMAKE_FIND_ROOT_PATH "${PS4_TOOLCHAIN}")
set(CMAKE_FIND_ROOT_PATH_MODE_PROGRAM NEVER)
set(CMAKE_FIND_ROOT_PATH_MODE_LIBRARY ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_INCLUDE ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_PACKAGE ONLY)
