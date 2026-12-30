// Orbis libc shims linked into the PS4 video decode smoke ELF (p63).
//
// FFmpeg 6.1.6 built for x86_64-pc-freebsd12-elf calls BSD sysctl() CPU probes
// in libavutil/cpu.c and libavutil/random_seed.c; OpenOrbis's libc does not
// provide them, so the build script compiles FFmpeg with a minimal sysctl.h
// (scripts/ps4/ci/build-ffmpeg-orbis.sh) and the smoke ELF supplies these
// unavailable-probe stubs. sceLibcHeapExtendedAlloc / sceLibcHeapSize are the
// standard OpenOrbis grow-on-demand heap controls that FFmpeg needs because
// the default static heap is far too small for the H.264 decoder.
#include <cstddef>

extern "C" {

unsigned int sceLibcHeapExtendedAlloc = 1;
size_t sceLibcHeapSize = 0;

int sysctl(int* name, unsigned int namelen, void* oldp, size_t* oldlenp,
           const void* newp, size_t newlen) {
  (void)name;
  (void)namelen;
  (void)oldp;
  (void)oldlenp;
  (void)newp;
  (void)newlen;
  return -1;
}

int sysctlbyname(const char* name, void* oldp, size_t* oldlenp,
                 const void* newp, size_t newlen) {
  (void)name;
  (void)oldp;
  (void)oldlenp;
  (void)newp;
  (void)newlen;
  return -1;
}

}  // extern "C"
