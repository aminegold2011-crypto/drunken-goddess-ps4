// OpenOrbis / PS4 SDK availability for the PS4 translation units.
//
// DG_PLATFORM_PS4_SDK=1 selects the real OpenOrbis/sceKernel implementation in
// the *_ps4.cpp files.  DG_PLATFORM_PS4_SDK=0 is the host compile-check
// fallback: DG_PLATFORM_PS4 is still 1 (so the PS4 source files and the
// PS4-specific public behaviour are compiled), but the OS calls use portable
// host equivalents because <orbis/libkernel.h> is not available.
//
// CMake sets DG_PLATFORM_PS4_SDK explicitly after probing for
// <orbis/libkernel.h>.  When the macro is not provided, it is inferred from
// header availability, so a direct clang invocation with
// `-isystem <OpenOrbis>/include -DDG_PLATFORM_PS4=1` selects the SDK path
// while a host compile check without the OpenOrbis include path selects the
// fallback.
#pragma once

#include "platform/platform_config.h"

#if DG_PLATFORM_PS4
#  if !defined(DG_PLATFORM_PS4_SDK)
#    if defined(__has_include)
#      if __has_include(<orbis/libkernel.h>)
#        define DG_PLATFORM_PS4_SDK 1
#      else
#        define DG_PLATFORM_PS4_SDK 0
#      endif
#    else
#      define DG_PLATFORM_PS4_SDK 0
#    endif
#  endif
#else
#  ifdef DG_PLATFORM_PS4_SDK
#    undef DG_PLATFORM_PS4_SDK
#  endif
#  define DG_PLATFORM_PS4_SDK 0
#endif
