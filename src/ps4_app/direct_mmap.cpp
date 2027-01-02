// fix04: serve musl's anonymous heap mappings from PS4 direct memory.
//
// On PS4 a process has two disjoint memory pools: direct memory (physical,
// allocated with sceKernelAllocateDirectMemory) and flexible memory (what
// plain mmap(MAP_ANONYMOUS) draws from, and therefore what musl's malloc grows
// into). The flexible pool is much smaller than the direct pool, so a lazy
// asset loader that uses only a few tens of MiB on the host can still run the
// flexible pool dry on console and throw std::bad_alloc.
//
// This file interposes the three musl-internal symbols the allocator routes
// through (__mmap, __munmap, __madvise) instead of `mmap`, leaving every
// non-allocator mapping untouched. Anonymous read/write private mappings with
// no address hint are suballocated from 128 MiB direct-memory carve-outs; if
// direct memory cannot satisfy a request, it falls back to the platform's
// normal flexible-memory mmap.
//
// Adapted from orbis-compat (orbis_mmap.h / orbis_mmap.cpp),
// Copyright (c) 2026 Mikolaj Mikolajczyk, MIT License.
// https://github.com/orbis-ports/orbis-compat
//
// Host builds compile only the diagnostics snapshot (active == 0).

#include "ps4_app/crash_handler.h"

#if defined(__ORBIS__)

#include <orbis/libkernel.h>
#include <sys/mman.h>

#include <atomic>
#include <cerrno>
#include <cstddef>
#include <cstdint>
#include <cstring>

extern "C" void* __mmap(void* addr, size_t len, int prot, int flags, int fd,
                        off_t off);
extern "C" int __munmap(void* addr, size_t len);
extern "C" int __madvise(void* addr, size_t len, int advice);

namespace {

// musl's page quantum on this platform (0x4000, seen in malloc and
// __expand_heap in OpenOrbis libc.a).
constexpr std::uint64_t kPage = 0x4000;

// PS4 direct-memory allocation quantum (2 MiB).
constexpr std::uint64_t kDirectAlign = 0x200000;
static_assert(kDirectAlign % kPage == 0, "direct alignment must cover page");

constexpr std::uint64_t kCarveBytes = 128ull * 1024 * 1024;
constexpr std::uint32_t kMaxCarves = 12;
constexpr std::uint64_t kDirectCap = std::uint64_t(kMaxCarves) * kCarveBytes;

// 128 MiB / 240 KiB (the smallest mapping musl can ask for) is ~546 live
// blocks; a free block can only sit between two used ones, so 1536 covers the
// worst case.
constexpr std::uint32_t kMaxBlocks = 1536;

constexpr int kOwnedProt = PROT_READ | PROT_WRITE;
constexpr int kOwnedFlags = MAP_PRIVATE | MAP_ANON;
static_assert(kOwnedProt == 3 && kOwnedFlags == 0x1002,
              "PS4 mman.h no longer matches musl's mmap call shape");

// Sentinel error codes recorded when no sceKernel code was returned.
constexpr std::uint64_t kErrorMisalignedBase = 0xFFFFFFFFull;
constexpr std::uint64_t kErrorCapReached = 0xFFFFFFFEull;
constexpr std::uint64_t kErrorMaxCarves = 0xFFFFFFFDull;

struct Block {
  std::uint64_t off;
  std::uint64_t size;
  std::uint32_t used;
};

struct Carve {
  std::uint8_t* va;
  off_t phys;
  std::uint64_t size;
  std::uint32_t n;
  Block blk[kMaxBlocks];
};

// .bss: zeroed before any dynamic initializer runs (the first anonymous
// mapping can come from a static constructor).
Carve g_carves[kMaxCarves];
std::uint32_t g_carve_count = 0;

std::atomic<std::uint64_t> g_held_bytes{0};
std::atomic<std::uint64_t> g_live_bytes{0};
std::atomic<std::uint64_t> g_peak_live_bytes{0};
std::atomic<std::uint64_t> g_map_calls{0};
std::atomic<std::uint64_t> g_unmap_calls{0};
std::atomic<std::uint64_t> g_fallback_calls{0};
std::atomic<std::uint64_t> g_fallback_bytes{0};
std::atomic<std::uint64_t> g_anomalies{0};
std::atomic<std::uint64_t> g_last_error{0};
std::atomic<std::uint64_t> g_last_error_bytes{0};

// A pthread mutex cannot be used here: libkernel's mutex may allocate on
// first lock, which would re-enter malloc while its own mmap lock is held.
// Nothing in this lock or behind it allocates.
std::atomic<int> g_lock{0};

void lockAcquire() {
  unsigned spins = 0;
  for (;;) {
    int idle = 0;
    if (g_lock.compare_exchange_weak(idle, 1, std::memory_order_acquire,
                                     std::memory_order_relaxed)) {
      return;
    }
    if (++spins < 64) {
      __builtin_ia32_pause();
    } else {
      spins = 0;
      sceKernelUsleep(50);
    }
  }
}

void lockRelease() { g_lock.store(0, std::memory_order_release); }

struct LockGuard {
  LockGuard() { lockAcquire(); }
  ~LockGuard() { lockRelease(); }
};

std::uint64_t alignUp(std::uint64_t value, std::uint64_t alignment) {
  return (value + alignment - 1) & ~(alignment - 1);
}

void recordError(std::uint64_t code, std::uint64_t bytes) {
  g_last_error.store(code, std::memory_order_relaxed);
  g_last_error_bytes.store(bytes, std::memory_order_relaxed);
}

void noteLive(std::uint64_t bytes) {
  const std::uint64_t now =
      g_live_bytes.fetch_add(bytes, std::memory_order_relaxed) + bytes;
  std::uint64_t peak = g_peak_live_bytes.load(std::memory_order_relaxed);
  while (now > peak &&
         !g_peak_live_bytes.compare_exchange_weak(peak, now,
                                                  std::memory_order_relaxed)) {
  }
  g_map_calls.fetch_add(1, std::memory_order_relaxed);
}

std::uint8_t* allocInLocked(Carve& c, std::uint64_t len) {
  for (std::uint32_t i = 0; i < c.n; ++i) {
    Block& b = c.blk[i];
    if (b.used != 0 || b.size < len) {
      continue;
    }
    if (b.size == len) {
      b.used = 1;
      return c.va + b.off;
    }
    if (c.n >= kMaxBlocks) {
      continue;
    }
    std::memmove(&c.blk[i + 2], &c.blk[i + 1],
                 sizeof(Block) * (c.n - i - 1));
    c.blk[i + 1].off = b.off + len;
    c.blk[i + 1].size = b.size - len;
    c.blk[i + 1].used = 0;
    b.size = len;
    b.used = 1;
    ++c.n;
    return c.va + b.off;
  }
  return nullptr;
}

bool addCarveLocked(std::uint64_t need) {
  if (g_carve_count >= kMaxCarves) {
    recordError(kErrorMaxCarves, need);
    return false;
  }
  const std::uint64_t len =
      alignUp(need > kCarveBytes ? need : kCarveBytes, kDirectAlign);
  const std::uint64_t held = g_held_bytes.load(std::memory_order_relaxed);
  if (held + len > kDirectCap) {
    recordError(kErrorCapReached, need);
    return false;
  }

  off_t phys = 0;
  const int32_t alloc_rc = sceKernelAllocateDirectMemory(
      0, static_cast<off_t>(sceKernelGetDirectMemorySize()),
      static_cast<size_t>(len), static_cast<size_t>(kDirectAlign),
      ORBIS_KERNEL_WB_ONION, &phys);
  if (alloc_rc != 0) {
    recordError(static_cast<std::uint32_t>(alloc_rc), need);
    return false;
  }

  void* va = nullptr;
  const int32_t map_rc = sceKernelMapDirectMemory(
      &va, static_cast<size_t>(len), ORBIS_KERNEL_PROT_CPU_RW, 0, phys,
      static_cast<size_t>(kDirectAlign));
  if (map_rc != 0 || va == nullptr) {
    recordError(map_rc != 0 ? static_cast<std::uint32_t>(map_rc) : 1ull, need);
    sceKernelReleaseDirectMemory(phys, static_cast<size_t>(len));
    return false;
  }
  if ((reinterpret_cast<std::uintptr_t>(va) & (kPage - 1)) != 0) {
    recordError(kErrorMisalignedBase, need);
    sceKernelMunmap(va, static_cast<size_t>(len));
    sceKernelReleaseDirectMemory(phys, static_cast<size_t>(len));
    return false;
  }

  Carve& c = g_carves[g_carve_count];
  c.va = static_cast<std::uint8_t*>(va);
  c.phys = phys;
  c.size = len;
  c.n = 1;
  c.blk[0].off = 0;
  c.blk[0].size = len;
  c.blk[0].used = 0;
  ++g_carve_count;
  g_held_bytes.store(held + len, std::memory_order_relaxed);
  return true;
}

bool freeInLocked(Carve& c, std::uint8_t* p, std::uint64_t len) {
  const std::uint64_t off = static_cast<std::uint64_t>(p - c.va);
  std::uint32_t lo = 0;
  std::uint32_t hi = c.n;
  while (lo < hi) {
    const std::uint32_t mid = (lo + hi) / 2;
    if (c.blk[mid].off < off) {
      lo = mid + 1;
    } else {
      hi = mid;
    }
  }
  if (lo >= c.n || c.blk[lo].off != off || c.blk[lo].used == 0 ||
      c.blk[lo].size != len) {
    g_anomalies.fetch_add(1, std::memory_order_relaxed);
    return false;
  }
  c.blk[lo].used = 0;
  g_live_bytes.fetch_sub(len, std::memory_order_relaxed);
  g_unmap_calls.fetch_add(1, std::memory_order_relaxed);
  if (lo + 1 < c.n && c.blk[lo + 1].used == 0) {
    c.blk[lo].size += c.blk[lo + 1].size;
    std::memmove(&c.blk[lo + 1], &c.blk[lo + 2],
                 sizeof(Block) * (c.n - lo - 2));
    --c.n;
  }
  if (lo > 0 && c.blk[lo - 1].used == 0) {
    c.blk[lo - 1].size += c.blk[lo].size;
    std::memmove(&c.blk[lo], &c.blk[lo + 1],
                 sizeof(Block) * (c.n - lo - 1));
    --c.n;
  }
  return true;
}

Carve* carveOfLocked(const void* p) {
  const std::uint8_t* q = static_cast<const std::uint8_t*>(p);
  for (std::uint32_t i = 0; i < g_carve_count; ++i) {
    if (q >= g_carves[i].va && q < g_carves[i].va + g_carves[i].size) {
      return &g_carves[i];
    }
  }
  return nullptr;
}

bool isOwnedRequest(const void* addr, int prot, int flags, int fd, off_t off) {
  return addr == nullptr && prot == kOwnedProt && flags == kOwnedFlags &&
         fd < 0 && off == 0;
}

void* mapOwned(size_t len) {
  const std::uint64_t want = alignUp(static_cast<std::uint64_t>(len), kPage);
  std::uint8_t* out = nullptr;
  {
    LockGuard guard;
    for (std::uint32_t i = 0; i < g_carve_count && out == nullptr; ++i) {
      out = allocInLocked(g_carves[i], want);
    }
    if (out == nullptr && addCarveLocked(want)) {
      out = allocInLocked(g_carves[g_carve_count - 1], want);
    }
    if (out != nullptr) {
      noteLive(want);
    } else {
      g_fallback_calls.fetch_add(1, std::memory_order_relaxed);
      g_fallback_bytes.fetch_add(want, std::memory_order_relaxed);
    }
  }
  if (out != nullptr) {
    // musl's calloc skips clearing mapped chunks because a MAP_ANON mapping is
    // expected to be zero-filled.
    std::memset(out, 0, static_cast<size_t>(want));
    return out;
  }
  return ::mmap(nullptr, len, kOwnedProt, kOwnedFlags, -1, 0);
}

}  // namespace

extern "C" void* __mmap(void* addr, size_t len, int prot, int flags, int fd,
                        off_t off) {
  if (!isOwnedRequest(addr, prot, flags, fd, off)) {
    return ::mmap(addr, len, prot, flags, fd, off);
  }
  return mapOwned(len);
}

extern "C" int __munmap(void* addr, size_t len) {
  {
    LockGuard guard;
    if (Carve* c = carveOfLocked(addr)) {
      if (freeInLocked(*c, static_cast<std::uint8_t*>(addr),
                       alignUp(static_cast<std::uint64_t>(len), kPage))) {
        return 0;
      }
      errno = EINVAL;
      return -1;
    }
  }
  return ::munmap(addr, len);
}

// MADV_DONTNEED has no defined meaning on physically backed direct memory.
// musl calls it on the interior of freed large spans; answer success inside
// our carve-outs and forward everything else.
extern "C" int __madvise(void* addr, size_t len, int advice) {
  {
    LockGuard guard;
    if (carveOfLocked(addr) != nullptr) {
      return 0;
    }
  }
  return ::madvise(addr, len, advice);
}

#endif  // __ORBIS__

namespace dg::ps4app {

DirectMmapDiagnostics directMmapDiagnostics() noexcept {
  DirectMmapDiagnostics out;
#if defined(__ORBIS__)
  out.active = 1;
  out.carves = g_carve_count;
  out.held_bytes = g_held_bytes.load(std::memory_order_relaxed);
  out.live_bytes = g_live_bytes.load(std::memory_order_relaxed);
  out.peak_live_bytes = g_peak_live_bytes.load(std::memory_order_relaxed);
  out.map_calls = g_map_calls.load(std::memory_order_relaxed);
  out.unmap_calls = g_unmap_calls.load(std::memory_order_relaxed);
  out.fallback_calls = g_fallback_calls.load(std::memory_order_relaxed);
  out.fallback_bytes = g_fallback_bytes.load(std::memory_order_relaxed);
  out.anomalies = g_anomalies.load(std::memory_order_relaxed);
  out.last_error = g_last_error.load(std::memory_order_relaxed);
  out.last_error_bytes = g_last_error_bytes.load(std::memory_order_relaxed);
#endif
  return out;
}

}  // namespace dg::ps4app
