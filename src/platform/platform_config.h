// Platform target selection for the Drunken Goddess Reflux clean-room runtime.
//
// Exactly one of DG_PLATFORM_WINDOWS / DG_PLATFORM_LINUX / DG_PLATFORM_PS4 must
// evaluate to 1 in every translation unit.  By default the target is detected
// from the compiler's predefined macros.  Build systems (or tests that compile
// the PS4 stub on a host) may instead pass one of them as =1 on the command
// line; the other two then default to 0.
#pragma once

#if !defined(DG_PLATFORM_WINDOWS) && !defined(DG_PLATFORM_LINUX) && !defined(DG_PLATFORM_PS4)
#  if defined(__ORBIS__) || defined(__PS4__) || defined(DG_TARGET_PS4)
#    define DG_PLATFORM_WINDOWS 0
#    define DG_PLATFORM_LINUX 0
#    define DG_PLATFORM_PS4 1
#  elif defined(_WIN32)
#    define DG_PLATFORM_WINDOWS 1
#    define DG_PLATFORM_LINUX 0
#    define DG_PLATFORM_PS4 0
#  elif defined(__linux__)
#    define DG_PLATFORM_WINDOWS 0
#    define DG_PLATFORM_LINUX 1
#    define DG_PLATFORM_PS4 0
#  else
#    error "dg::platform: unsupported target; define DG_PLATFORM_WINDOWS, DG_PLATFORM_LINUX or DG_PLATFORM_PS4"
#  endif
#else
#  ifndef DG_PLATFORM_WINDOWS
#    define DG_PLATFORM_WINDOWS 0
#  endif
#  ifndef DG_PLATFORM_LINUX
#    define DG_PLATFORM_LINUX 0
#  endif
#  ifndef DG_PLATFORM_PS4
#    define DG_PLATFORM_PS4 0
#  endif
#endif

#if (DG_PLATFORM_WINDOWS + DG_PLATFORM_LINUX + DG_PLATFORM_PS4) != 1
#  error "dg::platform: exactly one of DG_PLATFORM_WINDOWS / DG_PLATFORM_LINUX / DG_PLATFORM_PS4 must be 1"
#endif

#if DG_PLATFORM_WINDOWS && !defined(_WIN32)
#  error "dg::platform: DG_PLATFORM_WINDOWS requires a Windows compiler"
#endif

// X11 window backend on Linux is optional at build time.  When CMake does not
// find the X11 development package it defines DG_PLATFORM_HAVE_X11=0 and the
// native window factory reports a clear error while WindowMode::Headless still
// works everywhere.
#if DG_PLATFORM_LINUX && !defined(DG_PLATFORM_HAVE_X11)
#  define DG_PLATFORM_HAVE_X11 0
#endif
