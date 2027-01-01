# Minimal CMake platform description for the Sony PS4 (Orbis) target.
#
# CMake does not ship an Orbis platform module.  Compiler/linker flags,
# OpenOrbis sysroot paths and the crt1.o/link.x setup live in
# cmake/toolchains/ps4.cmake; this file only provides the platform identity
# CMake expects and the PS4 ELF executable suffix (none).
set(CMAKE_EXECUTABLE_SUFFIX "")
