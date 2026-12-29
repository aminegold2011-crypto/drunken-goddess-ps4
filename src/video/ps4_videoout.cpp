#include "ps4_videoout.h"

#include <algorithm>
#include <cmath>
#include <cstring>
#include <limits>
#include <new>
#include <sstream>

namespace dg::video {
namespace {

void setError(std::string* error, const std::string& message) {
  if (error != nullptr) {
    *error = message;
  }
}

uint64_t secondsToMicros(double seconds) {
  if (!(seconds > 0.0) || !std::isfinite(seconds)) {
    return 0;
  }
  const double micros = seconds * 1e6;
  if (micros >= static_cast<double>(std::numeric_limits<uint64_t>::max())) {
    return std::numeric_limits<uint64_t>::max();
  }
  const uint64_t rounded = static_cast<uint64_t>(std::llround(micros));
  return rounded == 0 ? 1u : rounded;
}

constexpr uint64_t kMaxWaitIterations = 5000000ULL;

}  // namespace

bool computePs4VideoOutBufferLayout(uint32_t width, uint32_t height,
                                    uint32_t bufferCount, uint32_t pixelPitch,
                                    Ps4VideoOutBufferLayout* out,
                                    std::string* error) {
  if (out == nullptr) {
    setError(error, "VideoOut buffer layout output is null");
    return false;
  }
  *out = Ps4VideoOutBufferLayout{};
  if (width == 0 || height == 0) {
    setError(error, "VideoOut surface dimensions must be positive");
    return false;
  }
  if (bufferCount < 2 || bufferCount > 8) {
    setError(error, "VideoOut bufferCount must be in 2..8 for flipped scanout");
    return false;
  }
  const uint32_t effectivePitch = pixelPitch == 0 ? width : pixelPitch;
  if (effectivePitch < width) {
    setError(error, "VideoOut pixelPitch must be at least the surface width");
    return false;
  }
  const uint64_t pitchBytes = static_cast<uint64_t>(effectivePitch) * 4u;
  const uint64_t max = std::numeric_limits<uint64_t>::max();
  if (pitchBytes > max / static_cast<uint64_t>(height)) {
    setError(error, "VideoOut frame byte size overflows 64 bits");
    return false;
  }
  const uint64_t frameBytes = pitchBytes * static_cast<uint64_t>(height);
  if (frameBytes > max / static_cast<uint64_t>(bufferCount)) {
    setError(error, "VideoOut total buffer byte size overflows 64 bits");
    return false;
  }
  if (pitchBytes > std::numeric_limits<uint32_t>::max()) {
    setError(error, "VideoOut pixel pitch byte stride overflows 32 bits");
    return false;
  }
  out->width = width;
  out->height = height;
  out->bufferCount = bufferCount;
  out->pixelPitch = effectivePitch;
  out->pitchBytes = static_cast<uint32_t>(pitchBytes);
  out->frameBytes = frameBytes;
  out->totalBytes = frameBytes * static_cast<uint64_t>(bufferCount);
  return true;
}

uint32_t packRgba8ToPs4VideoOutWord(uint8_t r, uint8_t g, uint8_t b) noexcept {
  // OpenOrbis samples/_common/graphics.cpp DrawPixel:
  //   0x80000000 + (r << 16) + (g << 8) + b
  return 0x80000000u | (static_cast<uint32_t>(r) << 16) |
         (static_cast<uint32_t>(g) << 8) | static_cast<uint32_t>(b);
}

void convertRgba8ToPs4VideoOutWords(const uint8_t* src, uint32_t width,
                                    uint32_t height, uint32_t srcStrideBytes,
                                    uint32_t* dst,
                                    uint32_t dstPitchPixels) noexcept {
  if (src == nullptr || dst == nullptr || width == 0 || height == 0 ||
      srcStrideBytes < static_cast<uint64_t>(width) * 4u) {
    return;
  }
  for (uint32_t y = 0; y < height; ++y) {
    const uint8_t* srcRow = src + static_cast<size_t>(y) * srcStrideBytes;
    uint32_t* dstRow = dst + static_cast<size_t>(y) * dstPitchPixels;
    for (uint32_t x = 0; x < width; ++x) {
      dstRow[x] = packRgba8ToPs4VideoOutWord(srcRow[x * 4u], srcRow[x * 4u + 1u],
                                             srcRow[x * 4u + 2u]);
    }
  }
}

// ---------------------------------------------------------------------------
// HeapPs4VideoOutBufferAllocator
// ---------------------------------------------------------------------------

HeapPs4VideoOutBufferAllocator::~HeapPs4VideoOutBufferAllocator() {
  delete[] ownedBlock_;
  ownedBlock_ = nullptr;
  liveBytes_ = 0;
}

bool HeapPs4VideoOutBufferAllocator::allocate(uint32_t /*width*/,
                                              uint32_t /*height*/,
                                              uint32_t bufferCount,
                                              uint64_t frameBytes,
                                              std::vector<void*>* outBuffers,
                                              std::string* error) {
  if (outBuffers == nullptr) {
    setError(error, "heap VideoOut allocator output is null");
    return false;
  }
  outBuffers->clear();
  if (ownedBlock_ != nullptr) {
    setError(error, "heap VideoOut allocator already owns a block; release it "
                    "before allocating again");
    return false;
  }
  if (bufferCount == 0 || frameBytes == 0) {
    setError(error, "heap VideoOut allocator requires nonzero buffers/frameBytes");
    return false;
  }
  if (frameBytes > std::numeric_limits<size_t>::max() / bufferCount) {
    setError(error, "heap VideoOut allocation size overflows size_t");
    return false;
  }
  const size_t total = static_cast<size_t>(frameBytes) * bufferCount;
  uint8_t* block = new (std::nothrow) uint8_t[total];
  if (block == nullptr) {
    setError(error, "heap VideoOut buffer allocation failed (" +
                        std::to_string(total) + " bytes)");
    return false;
  }
  std::vector<void*> buffers;
  buffers.reserve(bufferCount);
  for (uint32_t i = 0; i < bufferCount; ++i) {
    buffers.push_back(block + static_cast<size_t>(frameBytes) * i);
  }
  ownedBlock_ = block;
  liveBytes_ = total;
  outBuffers->swap(buffers);
  return true;
}

void HeapPs4VideoOutBufferAllocator::release(const std::vector<void*>& buffers) {
  if (buffers.empty() || buffers[0] == nullptr || ownedBlock_ == nullptr ||
      buffers[0] != ownedBlock_) {
    return;
  }
  // The first pointer owns the single contiguous block; the other entries are
  // interiors of that block.
  delete[] ownedBlock_;
  ownedBlock_ = nullptr;
  liveBytes_ = 0;
}

// ---------------------------------------------------------------------------
// Ps4VideoOutSurface
// ---------------------------------------------------------------------------

Ps4VideoOutSurface::~Ps4VideoOutSurface() { close(); }

bool Ps4VideoOutSurface::open(const Ps4VideoOutConfig& config,
                              Ps4VideoOutDevice* device, Ps4VideoClock* clock,
                              void* const* buffers, std::string* error) {
  if (open_) {
    setError(error, "VideoOut surface is already open");
    return false;
  }
  if (device == nullptr || clock == nullptr) {
    ++stats_.openFailures;
    setError(error, "VideoOut surface requires a device and clock");
    return false;
  }
  if (buffers == nullptr) {
    ++stats_.openFailures;
    setError(error, "VideoOut surface requires buffer pointers");
    return false;
  }
  Ps4VideoOutBufferLayout layout;
  std::string layoutError;
  if (!computePs4VideoOutBufferLayout(config.width, config.height,
                                      config.bufferCount, config.pixelPitch,
                                      &layout, &layoutError)) {
    ++stats_.openFailures;
    setError(error, layoutError);
    return false;
  }
  if (config.bufferCount < 3) {
    ++stats_.openFailures;
    setError(error, "VideoOut triple buffering requires at least 3 buffers");
    return false;
  }
  if (config.maxPendingFlips < 1 ||
      config.maxPendingFlips >= config.bufferCount) {
    ++stats_.openFailures;
    setError(error,
             "VideoOut maxPendingFlips must be in 1..bufferCount-1 so a "
             "non-scanned buffer can be filled");
    return false;
  }
  if (config.flipType != kPs4VideoOutFlipVsync &&
      config.flipType != kPs4VideoOutFlipHsync) {
    ++stats_.openFailures;
    setError(error, "VideoOut flipType must be VSYNC(1) or HSYNC(2)");
    return false;
  }
  if (config.flipRate < kPs4VideoOutFlip60Hz ||
      config.flipRate > kPs4VideoOutFlip20Hz) {
    ++stats_.openFailures;
    setError(error, "VideoOut flipRate must be 60Hz(0), 30Hz(1) or 20Hz(2)");
    return false;
  }
  if (!(config.flipStallTimeoutSeconds > 0.0) ||
      !std::isfinite(config.flipStallTimeoutSeconds)) {
    ++stats_.openFailures;
    setError(error, "VideoOut flipStallTimeoutSeconds must be finite and positive");
    return false;
  }
  if (!(config.bufferWaitTimeoutSeconds > 0.0) ||
      !std::isfinite(config.bufferWaitTimeoutSeconds)) {
    ++stats_.openFailures;
    setError(error, "VideoOut bufferWaitTimeoutSeconds must be finite and positive");
    return false;
  }
  if (config.pollIntervalMicros == 0) {
    ++stats_.openFailures;
    setError(error, "VideoOut pollIntervalMicros must be positive");
    return false;
  }
  for (uint32_t i = 0; i < config.bufferCount; ++i) {
    if (buffers[i] == nullptr) {
      ++stats_.openFailures;
      setError(error, "VideoOut buffer pointer " + std::to_string(i) +
                          " is null");
      return false;
    }
  }

  config_ = config;
  layout_ = layout;
  device_ = device;
  clock_ = clock;
  buffers_.assign(buffers, buffers + config.bufferCount);
  handle_ = -1;
  registered_ = false;
  open_ = false;
  failed_ = false;
  lastError_.clear();
  pending_.clear();
  lastStatusNum_ = 0;
  completedFlips_ = 0;
  currentBuffer_ = -1;
  lastFlipArg_ = 0;
  nextFlipArg_ = 1;
  nextSlot_ = 0;
  hasPresented_ = false;
  lastPresentedSlot_ = 0;
  lastProgressMicros_ = 0;

  auto failOpen = [&](const std::string& message) {
    ++stats_.openFailures;
    lastError_ = message;
    setError(error, message);
    if (handle_ >= 0 && device_ != nullptr) {
      if (registered_) {
        device_->unregisterBuffers(handle_, 0);
        registered_ = false;
      }
      device_->close(handle_);
      ++stats_.closeCount;
      handle_ = -1;
    }
    open_ = false;
    pending_.clear();
    currentBuffer_ = -1;
    return false;
  };

  const int32_t handle = device_->open(config.userId, config.busId, 0, nullptr);
  if (handle < 0) {
    return failOpen("sceVideoOutOpen failed rc=" + std::to_string(handle));
  }
  handle_ = handle;

  Ps4VideoOutBufferAttribute attr;
  attr.format = config.format;
  attr.tmode = static_cast<int32_t>(config.tilingMode);
  attr.aspect = static_cast<int32_t>(config.aspectRatio);
  attr.width = config.width;
  attr.height = config.height;
  attr.pixelPitch = layout_.pixelPitch;
  int32_t rc = device_->setBufferAttribute(attr);
  if (rc < 0) {
    return failOpen("sceVideoOutSetBufferAttribute failed rc=" +
                    std::to_string(rc));
  }

  rc = device_->registerBuffers(handle_, 0, buffers_.data(),
                                static_cast<int32_t>(buffers_.size()), attr);
  if (rc < 0) {
    return failOpen("sceVideoOutRegisterBuffers failed rc=" +
                    std::to_string(rc));
  }
  registered_ = true;

  rc = device_->setFlipRate(handle_, config.flipRate);
  if (rc < 0) {
    return failOpen("sceVideoOutSetFlipRate failed rc=" + std::to_string(rc));
  }

  open_ = true;
  lastProgressMicros_ = clock_->nowMicros();
  ++stats_.openCount;
  return true;
}

void Ps4VideoOutSurface::releaseDevice() {
  if (device_ != nullptr && handle_ >= 0) {
    if (registered_) {
      device_->unregisterBuffers(handle_, 0);
      registered_ = false;
    }
    device_->close(handle_);
    ++stats_.closeCount;
    handle_ = -1;
  }
  open_ = false;
  pending_.clear();
  currentBuffer_ = -1;
}

void Ps4VideoOutSurface::close() { releaseDevice(); }

bool Ps4VideoOutSurface::slotPending(uint32_t slot) const noexcept {
  for (const PendingFlip& flip : pending_) {
    if (flip.slot == slot) {
      return true;
    }
  }
  return false;
}

void Ps4VideoOutSurface::processStatus(const Ps4FlipStatus& status,
                                       uint64_t nowMicros) {
  ++stats_.statusPolls;
  const int32_t cb = status.currentBuffer;
  currentBuffer_ =
      (cb >= 0 && cb < static_cast<int32_t>(layout_.bufferCount)) ? cb : -1;

  bool progressed = false;
  if (status.flipArg > 0) {
    // OpenOrbis reports the flipArg of the most recently completed flip; the
    // sample waits on flipArg == frameID. Retire every queued flip up to it.
    while (!pending_.empty() && pending_.front().arg <= status.flipArg) {
      const PendingFlip flip = pending_.front();
      pending_.pop_front();
      ++completedFlips_;
      ++stats_.flipsCompleted;
      if (flip.arg > lastFlipArg_) {
        lastFlipArg_ = flip.arg;
      }
      progressed = true;
    }
    if (status.flipArg > lastFlipArg_) {
      lastFlipArg_ = status.flipArg;
    }
    if (status.num > lastStatusNum_) {
      lastStatusNum_ = status.num;
    }
  } else if (status.num > lastStatusNum_) {
    // Devices/mocks that only report the completed flip count.
    uint64_t delta = status.num - lastStatusNum_;
    lastStatusNum_ = status.num;
    while (delta > 0 && !pending_.empty()) {
      const PendingFlip flip = pending_.front();
      pending_.pop_front();
      ++completedFlips_;
      ++stats_.flipsCompleted;
      if (flip.arg > lastFlipArg_) {
        lastFlipArg_ = flip.arg;
      }
      --delta;
      progressed = true;
    }
  }
  if (pending_.empty() || progressed) {
    lastProgressMicros_ = nowMicros;
  }
}

bool Ps4VideoOutSurface::failClosed(const std::string& message,
                                    std::string* error) {
  lastError_ = message;
  failed_ = true;
  setError(error, message);
  ++stats_.failClosedEvents;
  releaseDevice();
  return false;
}

bool Ps4VideoOutSurface::submitFlipForSlot(uint32_t slot, const char* operation,
                                           std::string* error) {
  if (device_ == nullptr || handle_ < 0) {
    return failClosed(std::string(operation) +
                          ": VideoOut surface is not open",
                      error);
  }
  const int64_t arg = nextFlipArg_;
  int32_t rc = device_->submitFlip(handle_, static_cast<int32_t>(slot),
                                   config_.flipType, arg);
  if (rc < 0) {
    ++stats_.submitFailures;
    return failClosed(std::string(operation) +
                          ": sceVideoOutSubmitFlip failed rc=" +
                          std::to_string(rc),
                      error);
  }
  const bool wasEmpty = pending_.empty();
  pending_.push_back(PendingFlip{slot, arg});
  nextFlipArg_ = arg + 1;
  ++stats_.flipsSubmitted;
  if (wasEmpty) {
    lastProgressMicros_ = clock_ != nullptr ? clock_->nowMicros() : 0;
  }
  // c09 section 5.3: kick the GPU immediately after every submitted flip.
  rc = device_->submitDone();
  if (rc < 0) {
    ++stats_.submitDoneFailures;
    return failClosed(std::string(operation) +
                          ": sceGnmSubmitDone failed rc=" +
                          std::to_string(rc),
                      error);
  }
  return true;
}

bool Ps4VideoOutSurface::acquireSlot(uint32_t slot, bool allowCurrentSlot,
                                     std::string* error) {
  if (!open_ || failed_ || device_ == nullptr || clock_ == nullptr ||
      handle_ < 0) {
    setError(error, "VideoOut surface is not open");
    return false;
  }
  const uint64_t stallMicros = secondsToMicros(config_.flipStallTimeoutSeconds);
  const uint64_t bufferWaitMicros =
      secondsToMicros(config_.bufferWaitTimeoutSeconds);
  uint64_t slotWaitStart = clock_->nowMicros();

  for (uint64_t iteration = 0; iteration < kMaxWaitIterations; ++iteration) {
    Ps4FlipStatus status;
    const int32_t rc = device_->getFlipStatus(handle_, &status);
    if (rc < 0) {
      ++stats_.statusFailures;
      return failClosed("sceVideoOutGetFlipStatus failed rc=" +
                            std::to_string(rc),
                        error);
    }
    const uint64_t now = clock_->nowMicros();
    const uint64_t completedBefore = completedFlips_;
    processStatus(status, now);
    if (completedFlips_ != completedBefore) {
      slotWaitStart = now;
    }
    if (!pending_.empty() && now >= lastProgressMicros_ &&
        now - lastProgressMicros_ >= stallMicros) {
      ++stats_.flipStalls;
      return failClosed("VideoOut flip stall: " +
                            std::to_string(pending_.size()) +
                            " flip(s) pending with no progress for " +
                            std::to_string(config_.flipStallTimeoutSeconds) +
                            " s",
                        error);
    }
    const bool slotBusy =
        slotPending(slot) ||
        (!allowCurrentSlot && currentBuffer_ == static_cast<int32_t>(slot));
    const bool queueFull = pending_.size() >= config_.maxPendingFlips;
    if (!slotBusy && !queueFull) {
      return true;
    }
    if (slotBusy && !queueFull && now >= slotWaitStart &&
        now - slotWaitStart >= bufferWaitMicros) {
      ++stats_.bufferWaitTimeouts;
      return failClosed("VideoOut buffer slot " + std::to_string(slot) +
                            " remained busy for " +
                            std::to_string(config_.bufferWaitTimeoutSeconds) +
                            " s",
                        error);
    }
    clock_->sleepMicros(config_.pollIntervalMicros);
    ++stats_.waitSleeps;
  }
  return failClosed("VideoOut wait exceeded poll iteration limit", error);
}

bool Ps4VideoOutSurface::presentRgba(const VideoFrameView& frame,
                                     std::string* error) {
  if (!open_ || failed_ || handle_ < 0) {
    setError(error, failed_ ? "VideoOut surface failed closed: " + lastError_
                            : "VideoOut surface is not open");
    return false;
  }
  if (frame.data == nullptr) {
    setError(error, "VideoOut frame data is null");
    return false;
  }
  if (frame.format != PixelFormat::Rgba8) {
    setError(error, "VideoOut presentRgba requires RGBA8 input");
    return false;
  }
  if (frame.width != config_.width || frame.height != config_.height) {
    setError(error, "VideoOut frame dimensions " +
                        std::to_string(frame.width) + "x" +
                        std::to_string(frame.height) +
                        " do not match configured surface " +
                        std::to_string(config_.width) + "x" +
                        std::to_string(config_.height));
    return false;
  }
  const uint64_t minStride = static_cast<uint64_t>(frame.width) * 4u;
  if (frame.stride < minStride) {
    setError(error, "VideoOut frame stride smaller than width * 4");
    return false;
  }
  const uint64_t required =
      static_cast<uint64_t>(frame.stride) * frame.height;
  if (frame.sizeBytes < required) {
    setError(error, "VideoOut frame size smaller than stride * height");
    return false;
  }

  const uint32_t slot = nextSlot_;
  if (!acquireSlot(slot, false, error)) {
    return false;
  }
  // acquireSlot updates currentBuffer_/pending via the status poll, so double
  // check that the selected slot is truly writable before touching memory.
  if (slotPending(slot) ||
      currentBuffer_ == static_cast<int32_t>(slot)) {
    return failClosed("VideoOut slot became busy after acquisition", error);
  }
  uint32_t* dst = static_cast<uint32_t*>(buffers_[slot]);
  convertRgba8ToPs4VideoOutWords(frame.data, frame.width, frame.height,
                                 frame.stride, dst, layout_.pixelPitch);
  stats_.bytesCopied += static_cast<uint64_t>(frame.width) * frame.height * 4u;
  stats_.pixelsConverted += static_cast<uint64_t>(frame.width) * frame.height;

  if (!submitFlipForSlot(slot, "presentRgba", error)) {
    return false;
  }
  lastPresentedSlot_ = slot;
  hasPresented_ = true;
  nextSlot_ = (slot + 1u) % config_.bufferCount;
  ++stats_.framesPresented;
  return true;
}

bool Ps4VideoOutSurface::holdLastFrame(std::string* error) {
  if (!open_ || failed_ || handle_ < 0) {
    setError(error, failed_ ? "VideoOut surface failed closed: " + lastError_
                            : "VideoOut surface is not open");
    return false;
  }
  if (!hasPresented_) {
    setError(error, "VideoOut holdLastFrame requires a previously presented frame");
    return false;
  }
  const uint32_t slot = lastPresentedSlot_;
  // The held buffer may be the one currently scanned out; re-flipping it is
  // safe because it is not rewritten.
  if (!acquireSlot(slot, true, error)) {
    return false;
  }
  if (!submitFlipForSlot(slot, "holdLastFrame", error)) {
    return false;
  }
  ++stats_.heldFrames;
  return true;
}

void* Ps4VideoOutSurface::bufferData(uint32_t index) const {
  if (index >= buffers_.size()) {
    return nullptr;
  }
  return buffers_[index];
}

// ---------------------------------------------------------------------------
// Ps4VideoOutUploader
// ---------------------------------------------------------------------------

Ps4VideoOutUploader::Ps4VideoOutUploader(
    Ps4VideoOutDevice* device, Ps4VideoClock* clock,
    Ps4VideoOutBufferAllocator* allocator, const Ps4VideoOutConfig& config)
    : device_(device),
      clock_(clock),
      allocator_(allocator != nullptr ? allocator : &fallbackAllocator_),
      config_(config) {}

Ps4VideoOutUploader::~Ps4VideoOutUploader() { closeSurface(); }

void Ps4VideoOutUploader::releaseBuffers() {
  if (allocator_ != nullptr && !buffers_.empty()) {
    allocator_->release(buffers_);
    ++stats_.bufferReleases;
    buffers_.clear();
  }
}

void Ps4VideoOutUploader::clearBuffers() {
  for (void* buffer : buffers_) {
    if (buffer != nullptr) {
      std::memset(buffer, 0, static_cast<size_t>(layout_.frameBytes));
    }
  }
  stats_.bytesCleared += layout_.totalBytes;
}

void Ps4VideoOutUploader::closeSurface() {
  if (surface_.isOpen()) {
    surface_.close();
    ++stats_.surfacesClosed;
  } else {
    surface_.close();
  }
  releaseBuffers();
  open_ = false;
  width_ = 0;
  height_ = 0;
  layout_ = Ps4VideoOutBufferLayout{};
}

bool Ps4VideoOutUploader::openSurface(uint32_t width, uint32_t height,
                                      std::string* error) {
  if (device_ == nullptr || clock_ == nullptr || allocator_ == nullptr) {
    setError(error, "PS4 VideoOut uploader requires device, clock and allocator");
    return false;
  }
  if (open_ && width == width_ && height == height_) {
    return true;
  }
  Ps4VideoOutBufferLayout layout;
  std::string layoutError;
  if (!computePs4VideoOutBufferLayout(width, height, config_.bufferCount,
                                      config_.pixelPitch, &layout,
                                      &layoutError)) {
    setError(error, layoutError);
    return false;
  }
  if (open_) {
    closeSurface();
    ++stats_.geometryReopens;
  } else if (!buffers_.empty()) {
    releaseBuffers();
  }

  std::vector<void*> allocated;
  std::string allocError;
  if (!allocator_->allocate(width, height, config_.bufferCount,
                            layout.frameBytes, &allocated, &allocError)) {
    setError(error, allocError.empty()
                        ? std::string("VideoOut buffer allocation failed")
                        : allocError);
    return false;
  }
  if (allocated.size() != config_.bufferCount) {
    allocator_->release(allocated);
    setError(error, "VideoOut allocator returned wrong buffer count");
    return false;
  }
  for (void* p : allocated) {
    if (p == nullptr) {
      allocator_->release(allocated);
      setError(error, "VideoOut allocator returned a null buffer");
      return false;
    }
  }
  buffers_ = std::move(allocated);
  ++stats_.bufferAllocations;

  Ps4VideoOutConfig effective = config_;
  effective.width = width;
  effective.height = height;
  std::string openError;
  if (!surface_.open(effective, device_, clock_, buffers_.data(), &openError)) {
    releaseBuffers();
    setError(error, openError.empty() ? std::string("VideoOut surface open failed")
                                      : openError);
    return false;
  }
  layout_ = layout;
  width_ = width;
  height_ = height;
  open_ = true;
  ++stats_.surfacesOpened;
  if (config_.clearBuffersOnOpen) {
    clearBuffers();
  }
  return true;
}

bool Ps4VideoOutUploader::upload(const VideoFrameView& frame,
                                 std::string* error) {
  if (frame.data == nullptr) {
    ++stats_.failedUploads;
    setError(error, "PS4 VideoOut upload frame data is null");
    return false;
  }
  if (frame.width == 0 || frame.height == 0) {
    ++stats_.failedUploads;
    setError(error, "PS4 VideoOut upload frame dimensions must be positive");
    return false;
  }
  if (frame.format != PixelFormat::Rgba8) {
    ++stats_.failedUploads;
    setError(error, "PS4 VideoOut upload requires RGBA8 frames");
    return false;
  }
  const uint64_t minStride = static_cast<uint64_t>(frame.width) * 4u;
  if (frame.stride < minStride) {
    ++stats_.failedUploads;
    setError(error, "PS4 VideoOut upload frame stride smaller than width * 4");
    return false;
  }
  const uint64_t required =
      static_cast<uint64_t>(frame.stride) * frame.height;
  if (frame.sizeBytes < required) {
    ++stats_.failedUploads;
    setError(error, "PS4 VideoOut upload frame size smaller than stride * height");
    return false;
  }

  if (open_ && (frame.width != width_ || frame.height != height_)) {
    closeSurface();
    ++stats_.geometryReopens;
  }
  if (!open_) {
    std::string openError;
    if (!openSurface(frame.width, frame.height, &openError)) {
      ++stats_.failedUploads;
      setError(error, openError);
      return false;
    }
  }

  std::string presentError;
  if (!surface_.presentRgba(frame, &presentError)) {
    ++stats_.failedUploads;
    if (surface_.failed()) {
      // Fail-closed released the device handle inside the surface; drop the
      // scanout buffers too so the uploader is not left half-open.
      closeSurface();
    }
    setError(error, presentError.empty() ? surface_.lastError() : presentError);
    return false;
  }
  ++stats_.uploads;
  ++stats_.uploadedFrames;
  return true;
}

void Ps4VideoOutUploader::onVideoClosed() {
  ++stats_.videoCloses;
  closeSurface();
}

}  // namespace dg::video
