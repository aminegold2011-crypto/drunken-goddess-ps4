// OpenOrbis bindings for the PS4 VideoOut presenter core.
//
// Built only when DG_VIDEO_PS4_ORBIS=ON (and normally only for a PS4 target
// with OpenOrbis headers available). Every call below maps 1:1 to the public
// declarations pinned from OpenOrbis commit
// 0a1aaf9dd4a92695538bdeb09fb056d06dd11725:
//   include/orbis/VideoOut.h
//   include/orbis/GnmDriver.h
//   include/orbis/libkernel.h
//   include/orbis/_types/video.h
//   samples/_common/graphics.cpp (Scene2D::Init / allocateVideoMem / FrameWait)
#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

#include "ps4_videoout.h"

namespace dg::video {

// sceKernelGetProcessTime() microsecond clock and sceKernelUsleep().
class Ps4OrbisVideoClock final : public Ps4VideoClock {
 public:
  uint64_t nowMicros() override;
  void sleepMicros(uint32_t microseconds) override;
};

struct Ps4OrbisDirectMemoryConfig {
  // samples/_common/graphics.cpp allocateVideoMem(memSize, 0x200000).
  uint32_t alignment = 0x200000u;  // 2 MiB
  // sceKernelAllocateDirectMemory memory type: 3 (WB_GARLIC in sample).
  int32_t memoryType = 3;
  // sceKernelMapDirectMemory protection/flags: 0x33 in sample.
  int32_t protection = 0x33;
  int32_t flags = 0;
};

struct Ps4OrbisDirectMemoryStats {
  uint64_t allocations = 0;
  uint64_t allocationFailures = 0;
  uint64_t mapFailures = 0;
  uint64_t releases = 0;
  uint64_t bytesAllocated = 0;
  uint64_t bytesReleased = 0;
  int64_t lastOffset = 0;
  uint64_t lastSize = 0;
};

// Allocates one 2 MiB-aligned direct-memory block with
// sceKernelAllocateDirectMemory(0, sceKernelGetDirectMemorySize(), size,
// alignment, 3, &offset), maps it with
// sceKernelMapDirectMemory(&ptr, size, 0x33, 0, offset, alignment), and hands
// out evenly spaced frame pointers inside the mapping (same bump layout as
// samples/_common/graphics.cpp). release() calls
// sceKernelReleaseDirectMemory(offset, size).
class Ps4OrbisDirectMemoryAllocator final : public Ps4VideoOutBufferAllocator {
 public:
  explicit Ps4OrbisDirectMemoryAllocator(
      const Ps4OrbisDirectMemoryConfig& config = Ps4OrbisDirectMemoryConfig{});
  ~Ps4OrbisDirectMemoryAllocator() override;

  bool allocate(uint32_t width, uint32_t height, uint32_t bufferCount,
                uint64_t frameBytes, std::vector<void*>* outBuffers,
                std::string* error) override;
  void release(const std::vector<void*>& buffers) override;

  bool mapped() const noexcept { return mapped_; }
  int64_t mappedOffset() const noexcept { return mappedOffset_; }
  uint64_t mappedSize() const noexcept { return mappedSize_; }
  void* mappedBase() const noexcept { return mappedBase_; }
  const Ps4OrbisDirectMemoryConfig& config() const noexcept { return config_; }
  const Ps4OrbisDirectMemoryStats& stats() const noexcept { return stats_; }

 private:
  void releaseNative();

  Ps4OrbisDirectMemoryConfig config_;
  bool mapped_ = false;
  int64_t mappedOffset_ = 0;
  uint64_t mappedSize_ = 0;
  void* mappedBase_ = nullptr;
  Ps4OrbisDirectMemoryStats stats_;
};

// Thin Ps4VideoOutDevice implementation over the OpenOrbis VideoOut and GNM
// entry points. No PS4-specific state machine lives here; all queueing,
// timeout, stall and fail-closed logic is the host-tested Ps4VideoOutSurface.
class Ps4OrbisVideoOutDevice final : public Ps4VideoOutDevice {
 public:
  int32_t open(int32_t userId, int32_t busId, int32_t mode,
               const void* param) override;
  int32_t close(int32_t handle) override;
  int32_t setBufferAttribute(
      const Ps4VideoOutBufferAttribute& attr) override;
  int32_t registerBuffers(int32_t handle, int32_t index,
                          void* const* buffers, int32_t count,
                          const Ps4VideoOutBufferAttribute& attr) override;
  int32_t unregisterBuffers(int32_t handle, int32_t index) override;
  int32_t submitFlip(int32_t handle, int32_t bufferIndex, uint32_t flipType,
                     int64_t flipArg) override;
  int32_t setFlipRate(int32_t handle, int32_t flipRate) override;
  int32_t getFlipStatus(int32_t handle, Ps4FlipStatus* status) override;
  int32_t isFlipPending(int32_t handle) override;
  int32_t submitDone() override;
};

}  // namespace dg::video
