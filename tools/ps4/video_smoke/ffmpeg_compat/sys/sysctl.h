/* Minimal <sys/sysctl.h> for cross-building FFmpeg 6.1.6 for OpenOrbis Orbis
 * (x86_64-pc-freebsd12-elf). OpenOrbis libc has no BSD sysctl; FFmpeg's
 * libavutil CPU-count probes reference sysctl/sysctlbyname, which are supplied
 * unavailable (-1) by src/video/ps4/ffmpeg_orbis_compat.cpp in the smoke ELF.
 * See scripts/ps4/ci/build-ffmpeg-orbis.sh. */
#pragma once

#include <stddef.h>

#define CTL_HW 6
#define HW_NCPU 3

int sysctl(int*, unsigned int, void*, size_t*, const void*, size_t);
int sysctlbyname(const char*, void*, size_t*, const void*, size_t);
