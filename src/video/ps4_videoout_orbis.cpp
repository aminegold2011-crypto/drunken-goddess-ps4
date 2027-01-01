#include "ps4_videoout_orbis.h"

#if !defined(DG_VIDEO_PS4_ORBIS)
#error "ps4_videoout_orbis.cpp must only be compiled with DG_VIDEO_PS4_ORBIS=ON"
#endif

#include <cstddef>
#include <cstring>
#include <limits>

#include <orbis/GnmDriver.h>
#include <orbis/VideoOut.h>
#include <orbis/libkernel.h>

namespace dg::video {
namespace {

void setError(std::string* error, const std::string& message) {
  if (error != nullptr) {
    *error = message;
  }
}

// The presenter mirrors these two OpenOrbis structs by value. Verify layout so
// a header change cannot silently corrupt sceVideoOutRegisterBuffers /
// sceVideoOutGetFlipStatus.
static_assert(sizeof(Ps4VideoOutBufferAttribute) ==
                  sizeof(OrbisVideoOutBufferAttribute),
              "OrbisVideoOutBufferAttribute size mismatch");
static_assert(offsetof(Ps4VideoOutBufferAttribute, format) ==
                  offsetof(OrbisVideoOutBufferAttribute, format),
              "OrbisVideoOutBufferAttribute::format offset mismatch");
static_assert(offsetof(Ps4VideoOutBufferAttribute, tmode) ==
                  offsetof(OrbisVideoOutBufferAttribute, tmode),
              "OrbisVideoOutBufferAttribute::tmode offset mismatch");
static_assert(offsetof(Ps4VideoOutBufferAttribute, aspect) ==
                  offsetof(OrbisVideoOutBufferAttribute, aspect),
              "OrbisVideoOutBufferAttribute::aspect offset mismatch");
static_assert(offsetof(Ps4VideoOutBufferAttribute, width) ==
                  offsetof(OrbisVideoOutBufferAttribute, width),
              "OrbisVideoOutBufferAttribute::width offset mismatch");
static_assert(offsetof(Ps4VideoOutBufferAttribute, height) ==
                  offsetof(OrbisVideoOutBufferAttribute, height),
              "OrbisVideoOutBufferAttribute::height offset mismatch");
static_assert(offsetof(Ps4VideoOutBufferAttribute, pixelPitch) ==
                  offsetof(OrbisVideoOutBufferAttribute, pixelPitch),
              "OrbisVideoOutBufferAttribute::pixelPitch offset mismatch");
static_assert(sizeof(Ps4FlipStatus) == sizeof(OrbisVideoOutFlipStatus),
              "OrbisVideoOutFlipStatus size mismatch");
static_assert(offsetof(Ps4FlipStatus, num) ==
                  offsetof(OrbisVideoOutFlipStatus, num),
              "OrbisVideoOutFlipStatus::num offset mismatch");
static_assert(offsetof(Ps4FlipStatus, ptime) ==
                  offsetof(OrbisVideoOutFlipStatus, ptime),
              "OrbisVideoOutFlipStatus::ptime offset mismatch");
static_assert(offsetof(Ps4FlipStatus, stime) ==
                  offsetof(OrbisVideoOutFlipStatus, stime),
              "OrbisVideoOutFlipStatus::stime offset mismatch");
static_assert(offsetof(Ps4FlipStatus, flipArg) ==
                  offsetof(OrbisVideoOutFlipStatus, flipArg),
              "OrbisVideoOutFlipStatus::flipArg offset mismatch");
static_assert(offsetof(Ps4FlipStatus, numGpuFlipPending) ==
                  offsetof(OrbisVideoOutFlipStatus, numGpuFlipPending),
              "OrbisVideoOutFlipStatus::numGpuFlipPending offset mismatch");
static_assert(offsetof(Ps4FlipStatus, numFlipPending) ==
                  offsetof(OrbisVideoOutFlipStatus, numFlipPending),
              "OrbisVideoOutFlipStatus::numFlipPending offset mismatch");
static_assert(offsetof(Ps4FlipStatus, currentBuffer) ==
                  offsetof(OrbisVideoOutFlipStatus, currentBuffer),
              "OrbisVideoOutFlipStatus::currentBuffer offset mismatch");

void copyAttribute(const Ps4VideoOutBufferAttribute& src,
                   OrbisVideoOutBufferAttribute* dst) {
  std::memset(dst, 0, sizeof(*dst));
  dst->format = src.format;
  dst->tmode = src.tmode;
  dst->aspect = src.aspect;
  dst->width = src.width;
  dst->height = src.height;
  dst->pixelPitch = src.pixelPitch;
  // OpenOrbis marks reserved[2]; keep zeroed.
}

void copyFlipStatus(const OrbisVideoOutFlipStatus& src, Ps4FlipStatus* dst) {
  *dst = Ps4FlipStatus{};
  dst->num = src.num;
  dst->ptime = src.ptime;
  dst->stime = src.stime;
  dst->flipArg = src.flipArg;
  dst->numGpuFlipPending = src.numGpuFlipPending;
  dst->numFlipPending = src.numFlipPending;
  dst->currentBuffer = src.currentBuffer;
}

}  // namespace

uint64_t Ps4OrbisVideoClock::nowMicros() {
  return static_cast<uint64_t>(sceKernelGetProcessTime());
}

void Ps4OrbisVideoClock::sleepMicros(uint32_t microseconds) {
  if (microseconds > 0) {
    sceKernelUsleep(microseconds);
  }
}

// ---------------------------------------------------------------------------
// Ps4OrbisDirectMemoryAllocator
// ---------------------------------------------------------------------------

Ps4OrbisDirectMemoryAllocator::Ps4OrbisDirectMemoryAllocator(
    const Ps4OrbisDirectMemoryConfig& config)
    : config_(config) {}

Ps4OrbisDirectMemoryAllocator::~Ps4OrbisDirectMemoryAllocator() {
  releaseNative();
}

void Ps4OrbisDirectMemoryAllocator::releaseNative() {
  if (!mapped_) {
    return;
  }
  sceKernelReleaseDirectMemory(static_cast<off_t>(mappedOffset_),
                               static_cast<size_t>(mappedSize_));
  ++stats_.releases;
  stats_.bytesReleased += mappedSize_;
  mapped_ = false;
  mappedOffset_ = 0;
  mappedSize_ = 0;
  mappedBase_ = nullptr;
}

bool Ps4OrbisDirectMemoryAllocator::allocate(
    uint32_t /*width*/, uint32_t /*height*/, uint32_t bufferCount,
    uint64_t frameBytes, std::vector<void*>* outBuffers, std::string* error) {
  if (outBuffers == nullptr) {
    setError(error, "PS4 direct memory allocator output is null");
    return false;
  }
  outBuffers->clear();
  if (mapped_) {
    setError(error, "PS4 direct memory allocator already owns a mapping; "
                    "release it before allocating again");
    return false;
  }
  if (bufferCount == 0 || frameBytes == 0) {
    setError(error, "PS4 direct memory allocator requires nonzero buffers/frameBytes");
    return false;
  }
  if (frameBytes > std::numeric_limits<uint64_t>::max() / bufferCount) {
    setError(error, "PS4 direct memory allocation size overflows 64 bits");
    return false;
  }
  const uint64_t totalBytes = frameBytes * bufferCount;
  const uint64_t alignment = config_.alignment;
  if (alignment == 0 || (alignment & (alignment - 1)) != 0) {
    setError(error, "PS4 direct memory alignment must be a nonzero power of two");
    return false;
  }
  const uint64_t max64 = std::numeric_limits<uint64_t>::max();
  if (totalBytes > max64 - (alignment - 1)) {
    setError(error, "PS4 direct memory aligned size overflows 64 bits");
    return false;
  }
  const uint64_t alignedSize = (totalBytes + alignment - 1) / alignment * alignment;
  if (alignedSize > static_cast<uint64_t>(std::numeric_limits<size_t>::max())) {
    setError(error, "PS4 direct memory aligned size overflows size_t");
    return false;
  }

  // OpenOrbis samples/_common/graphics.cpp allocateVideoMem():
  //   sceKernelAllocateDirectMemory(0, sceKernelGetDirectMemorySize(),
  //                                 alignedSize, alignment, 3, &offset)
  off_t offset = 0;
  int32_t rc = sceKernelAllocateDirectMemory(
      0, static_cast<off_t>(sceKernelGetDirectMemorySize()),
      static_cast<size_t>(alignedSize), static_cast<size_t>(alignment),
      config_.memoryType, &offset);
  if (rc < 0) {
    ++stats_.allocationFailures;
    setError(error, "sceKernelAllocateDirectMemory failed rc=" +
                        std::to_string(rc));
    return false;
  }

  void* base = nullptr;
  rc = sceKernelMapDirectMemory(&base, static_cast<size_t>(alignedSize),
                                config_.protection, config_.flags, offset,
                                static_cast<size_t>(alignment));
  if (rc < 0 || base == nullptr) {
    ++stats_.mapFailures;
    sceKernelReleaseDirectMemory(offset, static_cast<size_t>(alignedSize));
    setError(error, "sceKernelMapDirectMemory failed rc=" +
                        std::to_string(rc));
    return false;
  }

  mapped_ = true;
  mappedOffset_ = static_cast<int64_t>(offset);
  mappedSize_ = alignedSize;
  mappedBase_ = base;
  ++stats_.allocations;
  stats_.bytesAllocated += alignedSize;
  stats_.lastOffset = mappedOffset_;
  stats_.lastSize = alignedSize;

  std::vector<void*> buffers;
  buffers.reserve(bufferCount);
  uint8_t* const bytes = static_cast<uint8_t*>(base);
  for (uint32_t i = 0; i < bufferCount; ++i) {
    buffers.push_back(bytes + static_cast<size_t>(frameBytes) * i);
  }
  outBuffers->swap(buffers);
  return true;
}

void Ps4OrbisDirectMemoryAllocator::release(
    const std::vector<void*>& /*buffers*/) {
  releaseNative();
}

// ---------------------------------------------------------------------------
// Ps4OrbisVideoOutDevice
// ---------------------------------------------------------------------------

int32_t Ps4OrbisVideoOutDevice::open(int32_t userId, int32_t busId,
                                     int32_t mode, const void* param) {
  return sceVideoOutOpen(static_cast<OrbisUserServiceUserId>(userId), busId,
                         mode, param);
}

int32_t Ps4OrbisVideoOutDevice::close(int32_t handle) {
  return sceVideoOutClose(handle);
}

int32_t Ps4OrbisVideoOutDevice::setBufferAttribute(
    const Ps4VideoOutBufferAttribute& attr) {
  OrbisVideoOutBufferAttribute native;
  copyAttribute(attr, &native);
  // OpenOrbis declaration:
  //   void sceVideoOutSetBufferAttribute(void*, uint32_t format,
  //       uint32_t tmode, uint32_t aspect, uint32_t width, uint32_t height,
  //       uint32_t pixelPitch);
  sceVideoOutSetBufferAttribute(&native, static_cast<uint32_t>(attr.format),
                                static_cast<uint32_t>(attr.tmode),
                                static_cast<uint32_t>(attr.aspect), attr.width,
                                attr.height, attr.pixelPitch);
  return 0;
}

int32_t Ps4OrbisVideoOutDevice::registerBuffers(
    int32_t handle, int32_t index, void* const* buffers, int32_t count,
    const Ps4VideoOutBufferAttribute& attr) {
  OrbisVideoOutBufferAttribute native;
  copyAttribute(attr, &native);
  return sceVideoOutRegisterBuffers(handle, index, buffers, count, &native);
}

int32_t Ps4OrbisVideoOutDevice::unregisterBuffers(int32_t handle,
                                                  int32_t index) {
  return sceVideoOutUnregisterBuffers(handle, index);
}

int32_t Ps4OrbisVideoOutDevice::submitFlip(int32_t handle, int32_t bufferIndex,
                                           uint32_t flipType,
                                           int64_t flipArg) {
  return sceVideoOutSubmitFlip(handle, bufferIndex, flipType, flipArg);
}

int32_t Ps4OrbisVideoOutDevice::setFlipRate(int32_t handle, int32_t flipRate) {
  return sceVideoOutSetFlipRate(handle, flipRate);
}

int32_t Ps4OrbisVideoOutDevice::getFlipStatus(int32_t handle,
                                              Ps4FlipStatus* status) {
  if (status == nullptr) {
    return -1;
  }
  OrbisVideoOutFlipStatus native;
  std::memset(&native, 0, sizeof(native));
  const int32_t rc = sceVideoOutGetFlipStatus(handle, &native);
  if (rc >= 0) {
    copyFlipStatus(native, status);
  }
  return rc;
}

int32_t Ps4OrbisVideoOutDevice::isFlipPending(int32_t handle) {
  return sceVideoOutIsFlipPending(handle);
}

int32_t Ps4OrbisVideoOutDevice::submitDone() { return sceGnmSubmitDone(); }

}  // namespace dg::video
