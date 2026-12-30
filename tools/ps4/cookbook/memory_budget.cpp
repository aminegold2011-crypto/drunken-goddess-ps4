// PS4 memory budget cookbook snippet: query unified direct-memory size/type,
// allocate + map + release a GPU-visible direct-memory arena with libkernel,
// and use OpenGNM's GnmDirectMemory wrapper (which does the same two calls
// internally on OPENGNM_ORBIS).
//
// Compile-checked against OpenOrbis v0.5.4 <orbis/libkernel.h> and OpenGNM
// include/gnm_helpers.h (console-PENDING). Mirrors
//   - src/video/ps4_videoout_orbis.cpp (Ps4OrbisDirectMemoryAllocator)
//   - OpenOrbis samples/_common/graphics.cpp allocateVideoMem(memSize, 0x200000)
//     cited in src/video/ps4_videoout_orbis.h
//   - WebKit/OpenGNM src/helpers.c sceGnmDirectMemoryAllocate/Release
//   - docs/ps4/runtime_constraints.md section 3 (budget table, all [ASSUMED])
//
// Pins: OpenGNM 4b295ca54c82c83acf308d1c646a2dfa9ae57350
//       OpenOrbis v0.5.4.
// Link libraries: -lkernel (plus libOpenGNM helpers for sceGnmDirectMemory*).
//
// WARNING on sceKernelAvailableDirectMemorySize: OpenOrbis v0.5.4 declares
//   int32_t sceKernelAvailableDirectMemorySize(off_t, off_t, size_t, off_t, size_t);
// The last parameter is declared as a size_t VALUE rather than size_t*, which
// cannot be a real out-pointer; the prototype is treated as unreversed/broken
// and is NOT called in this snippet. Use sceKernelGetDirectMemorySize() for
// the total pool and track allocations in your own arena tracker until the
// real out-pointer signature is verified on hardware.
#include <gnm.h>
#include <orbis/libkernel.h>

#include <sys/types.h>

#include <cstddef>
#include <cstdint>
#include <cstring>

// libkernel direct-memory allocation numbers used by the repo's PS4 VideoOut
// allocator and OpenOrbis samples (src/video/ps4_videoout_orbis.h defaults):
//   alignment   0x200000 (2 MiB, power of two)
//   memoryType  3        (WB_GARLIC / GNM_DIRECT_MEMORY_TYPE_WC_GARLIC == 3)
//   protection  0x33     (CPU RW | GPU RW: 0x03 | 0x10 | 0x20)
//   flags       0
constexpr uint32_t kCookbookDirectAlignment = 0x200000u;
constexpr int32_t kCookbookDirectMemoryType = 3;
constexpr int32_t kCookbookDirectProtection = 0x33;

// OpenGNM helper constants (include/gnm_helpers.h lines 16-22) must agree
// with the raw libkernel numbers above for the wrappers below to be valid.
static_assert(GNM_DIRECT_MEMORY_TYPE_WC_GARLIC == kCookbookDirectMemoryType,
              "OpenGNM WC_GARLIC memory type changed");
static_assert(GNM_ALIGNMENT_SHADER_BYTES == 256, "shader alignment changed");
static_assert(GNM_ALIGNMENT_FETCHSHADER_BYTES == 4, "fetch-shader alignment changed");

struct DgCookbookArena {
  void* mapped;        // CPU-visible mapping returned by MapDirectMemory
  int64_t direct_offset;  // physical/direct offset returned by Allocate
  uint64_t size;       // aligned size
  uint64_t alignment;
  int32_t memory_type;
  int32_t protection;
};

namespace {

bool is_power_of_two(uint64_t v) { return v != 0 && (v & (v - 1)) == 0; }

bool align_up(uint64_t value, uint64_t alignment, uint64_t* out) {
  if (!is_power_of_two(alignment)) {
    return false;
  }
  const uint64_t mask = alignment - 1;
  if (value > UINT64_MAX - mask) {
    return false;
  }
  *out = (value + mask) & ~mask;
  return true;
}

}  // namespace

// Returns the total unified direct-memory pool size in bytes
// (sceKernelGetDirectMemorySize). This is the hard upper bound for GPU-visible
// direct memory; the runtime budget targets in runtime_constraints.md section
// 3 (e.g. 2,496 MiB hard cap with video) are [ASSUMED] and must be compared
// against this value and c12 telemetry on device.
extern "C" uint64_t dg_cookbook_direct_memory_total() {
  return static_cast<uint64_t>(sceKernelGetDirectMemorySize());
}

// Queries the memory type/offset/size for a direct-memory offset via
// sceKernelGetDirectMemoryType. Returns the raw libkernel return code.
extern "C" int32_t dg_cookbook_direct_memory_type_at(int64_t offset,
                                                     int32_t* out_type,
                                                     int64_t* out_start,
                                                     int64_t* out_size) {
  if (out_type == nullptr || out_start == nullptr || out_size == nullptr) {
    return -1;
  }
  int32_t type = -1;
  off_t start = 0;
  off_t size = 0;
  const int32_t rc = sceKernelGetDirectMemoryType(
      static_cast<off_t>(offset), &type, &start, &size);
  if (rc == 0) {
    *out_type = type;
    *out_start = static_cast<int64_t>(start);
    *out_size = static_cast<int64_t>(size);
  }
  return rc;
}

// Allocates and maps one GPU-visible direct-memory arena. Follows OpenGNM's
// sceGnmDirectMemoryAllocate order: align size up, AllocateDirectMemory over
// [0, GetDirectMemorySize()), then MapDirectMemory with protection/flags.
// Returns 0 on success; on failure the arena is zeroed and a negative kernel
// code is returned (or -EINVAL-style synthetic code for bad arguments).
extern "C" int32_t dg_cookbook_direct_memory_alloc(
    uint64_t size, uint64_t alignment, int32_t memory_type, int32_t protection,
    DgCookbookArena* out) {
  if (out == nullptr || size == 0 || !is_power_of_two(alignment) ||
      alignment > UINT64_MAX / 2) {
    return -22;  // caller bug; libkernel uses negative codes on failure
  }
  std::memset(out, 0, sizeof(*out));
  uint64_t aligned = 0;
  if (!align_up(size, alignment, &aligned) ||
      aligned > static_cast<uint64_t>(SIZE_MAX)) {
    return -75;  // EOVERFLOW-style synthetic code
  }

  off_t offset = 0;
  int32_t rc = sceKernelAllocateDirectMemory(
      0, static_cast<off_t>(sceKernelGetDirectMemorySize()),
      static_cast<size_t>(aligned), static_cast<size_t>(alignment),
      memory_type, &offset);
  if (rc < 0) {
    return rc;
  }

  void* mapped = nullptr;
  rc = sceKernelMapDirectMemory(&mapped, static_cast<size_t>(aligned),
                                protection, /*flags=*/0, offset,
                                static_cast<size_t>(alignment));
  if (rc < 0 || mapped == nullptr) {
    (void)sceKernelReleaseDirectMemory(offset, static_cast<size_t>(aligned));
    return rc < 0 ? rc : -12;
  }

  out->mapped = mapped;
  out->direct_offset = static_cast<int64_t>(offset);
  out->size = aligned;
  out->alignment = alignment;
  out->memory_type = memory_type;
  out->protection = protection;
  return 0;
}

// Convenience wrapper using the repo/sample VideoOut defaults
// (kCookbookDirectAlignment, WC_GARLIC type 3, protection 0x33).
extern "C" int32_t dg_cookbook_direct_memory_alloc_default(
    uint64_t size, DgCookbookArena* out) {
  return dg_cookbook_direct_memory_alloc(
      size, kCookbookDirectAlignment, kCookbookDirectMemoryType,
      kCookbookDirectProtection, out);
}

// Unmaps and releases an arena allocated by dg_cookbook_direct_memory_alloc.
extern "C" int32_t dg_cookbook_direct_memory_free(DgCookbookArena* arena) {
  if (arena == nullptr || arena->mapped == nullptr) {
    return 0;
  }
  int32_t rc = sceKernelMunmap(arena->mapped, static_cast<size_t>(arena->size));
  const int32_t rel = sceKernelReleaseDirectMemory(
      static_cast<off_t>(arena->direct_offset), static_cast<size_t>(arena->size));
  if (rc == 0) {
    rc = rel;
  }
  std::memset(arena, 0, sizeof(*arena));
  return rc;
}

// OpenGNM convenience wrapper equivalent to the pair above: allocates a
// GnmDirectMemory block with GNM_PROT_CPU_GPU_RW (0x33) and WC_GARLIC (3).
// Used for shader headers/code (256-byte aligned), render targets, textures
// and VideoOut scanout buffers. Returns GNM_ERROR_OK (0) on success.
extern "C" int dg_cookbook_gnm_direct_memory_alloc(GnmDirectMemory* mem,
                                                   uint64_t size,
                                                   uint64_t alignment) {
  if (mem == nullptr || size == 0) {
    return GNM_ERROR_INVALID_ARGS;
  }
  return static_cast<int>(sceGnmDirectMemoryAllocate(
      mem, size, alignment, GNM_DIRECT_MEMORY_TYPE_WC_GARLIC,
      GNM_PROT_CPU_GPU_RW));
}

// Releases a block allocated by dg_cookbook_gnm_direct_memory_alloc and zeroes
// the struct (sceGnmDirectMemoryRelease does that itself).
extern "C" void dg_cookbook_gnm_direct_memory_free(GnmDirectMemory* mem) {
  if (mem != nullptr) {
    sceGnmDirectMemoryRelease(mem);
  }
}
