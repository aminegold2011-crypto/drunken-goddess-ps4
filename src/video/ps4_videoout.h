// PS4 sceVideoOut triple-buffer presenter core + VideoFrameUploader.
//
// Implements the presentation path from docs/ps4/video_playback.md section 5.3
// and docs/architecture/video.md section 4.2:
//   * sceVideoOutOpen / sceVideoOutSetBufferAttribute(0x80000000, linear, 16:9)
//   * sceVideoOutRegisterBuffers with 3 direct-memory frame buffers
//   * sceVideoOutSetFlipRate(60 Hz)
//   * wait for a free (not pending, not currently scanned) buffer using
//     sceVideoOutGetFlipStatus, bounded flip queue (<= 2 pending)
//   * convert RGBA8 to the 32-bit word 0x80000000 | (r<<16) | (g<<8) | b
//     (OpenOrbis samples/_common/graphics.cpp DrawPixel; ps4-cast gfx.c)
//   * sceVideoOutSubmitFlip(..., ORBIS_VIDEO_OUT_FLIP_VSYNC, frameID) followed
//     immediately by sceGnmSubmitDone()
//   * hold-last-frame re-flip, idempotent teardown, fail-closed release on
//     negative return codes, flip stalls (>3 s) or buffer wait timeouts.
//
// All state-machine, conversion, pacing and error-handling logic lives in
// ps4_videoout.cpp and is compiled on every host/PS4 build with an abstract
// device/clock/allocator. The real OpenOrbis bindings live in
// ps4_videoout_orbis.cpp (built only when DG_VIDEO_PS4_ORBIS=ON).
#pragma once

#include <cstddef>
#include <cstdint>
#include <deque>
#include <string>
#include <vector>

#include "video_types.h"
#include "video_uploader.h"

namespace dg::video {

// Constants verified against OpenOrbis commit
// 0a1aaf9dd4a92695538bdeb09fb056d06dd11725:
//   include/orbis/_types/video.h and samples/_common/graphics.cpp.
constexpr uint32_t kPs4VideoOutUserMain = 0xFF;  // ORBIS_VIDEO_USER_MAIN
constexpr int32_t kPs4VideoOutBusMain = 0;       // ORBIS_VIDEO_OUT_BUS_MAIN
constexpr uint32_t kPs4VideoOutFlipVsync = 1;    // ORBIS_VIDEO_OUT_FLIP_VSYNC
constexpr uint32_t kPs4VideoOutFlipHsync = 2;    // ORBIS_VIDEO_OUT_FLIP_HSYNC
constexpr int32_t kPs4VideoOutFlip60Hz = 0;      // ORBIS_VIDEO_OUT_FLIP_60HZ
constexpr int32_t kPs4VideoOutFlip30Hz = 1;      // ORBIS_VIDEO_OUT_FLIP_30HZ
constexpr int32_t kPs4VideoOutFlip20Hz = 2;      // ORBIS_VIDEO_OUT_FLIP_20HZ
constexpr uint32_t kPs4VideoOutTilingTile = 0;   // TILING_MODE_TILE
constexpr uint32_t kPs4VideoOutTilingLinear = 1; // TILING_MODE_LINEAR
constexpr uint32_t kPs4VideoOutAspect16x9 = 0;   // ASPECT_RATIO_16_9
// OpenOrbis graphics sample DrawPixel and ps4-cast use 0x80000000 words.
constexpr uint32_t kPs4VideoOutPixelFormatLinear32 = 0x80000000u;
// include/orbis/_types/video.h:
//   #define ORBIS_VIDEO_OUT_PIXEL_FORMAT_A8B8G8R8_SRGB 0x80002200
constexpr uint32_t kPs4VideoOutPixelFormatA8B8G8R8Srgb = 0x80002200u;

// Mirror of OrbisVideoOutBufferAttribute (include/orbis/_types/video.h).
// Layout: 40 bytes, identical field order/types to the OpenOrbis struct.
struct Ps4VideoOutBufferAttribute {
  int32_t format = static_cast<int32_t>(kPs4VideoOutPixelFormatLinear32);
  int32_t tmode = static_cast<int32_t>(kPs4VideoOutTilingLinear);
  int32_t aspect = static_cast<int32_t>(kPs4VideoOutAspect16x9);
  uint32_t width = 0;
  uint32_t height = 0;
  uint32_t pixelPitch = 0;
  uint64_t reserved[2] = {0, 0};
};
static_assert(sizeof(Ps4VideoOutBufferAttribute) == 40,
              "OrbisVideoOutBufferAttribute is 40 bytes");

// Mirror of OrbisVideoOutFlipStatus (include/orbis/_types/video.h).
// Layout: 64 bytes, identical field order/types to the OpenOrbis struct.
struct Ps4FlipStatus {
  uint64_t num = 0;
  uint64_t ptime = 0;
  uint64_t stime = 0;
  int64_t flipArg = 0;
  uint64_t reserved[2] = {0, 0};
  int32_t numGpuFlipPending = 0;
  int32_t numFlipPending = 0;
  int32_t currentBuffer = -1;
  uint32_t reserved1 = 0;
};
static_assert(sizeof(Ps4FlipStatus) == 64,
              "OrbisVideoOutFlipStatus is 64 bytes");

struct Ps4VideoOutConfig {
  uint32_t width = 1280;
  uint32_t height = 720;
  uint32_t bufferCount = 3;
  int32_t format = static_cast<int32_t>(kPs4VideoOutPixelFormatLinear32);
  uint32_t tilingMode = kPs4VideoOutTilingLinear;
  uint32_t aspectRatio = kPs4VideoOutAspect16x9;
  uint32_t flipType = kPs4VideoOutFlipVsync;
  int32_t flipRate = kPs4VideoOutFlip60Hz;
  int32_t userId = static_cast<int32_t>(kPs4VideoOutUserMain);
  int32_t busId = kPs4VideoOutBusMain;
  // Pixel pitch passed to sceVideoOutSetBufferAttribute; 0 means width
  // (the OpenOrbis sample passes width, not bytes).
  uint32_t pixelPitch = 0;
  // Never queue more than 2 uncompleted flips (c09 section 5.3).
  uint32_t maxPendingFlips = 2;
  // Fail closed when pending flips make no progress for this long.
  double flipStallTimeoutSeconds = 3.0;
  // Fail closed when a target buffer is still busy after this long.
  double bufferWaitTimeoutSeconds = 1.0;
  uint32_t pollIntervalMicros = 1000;
  bool clearBuffersOnOpen = true;
};

struct Ps4VideoOutBufferLayout {
  uint32_t width = 0;
  uint32_t height = 0;
  uint32_t bufferCount = 0;
  uint32_t pixelPitch = 0;   // pixels
  uint32_t pitchBytes = 0;   // pixelPitch * 4
  uint64_t frameBytes = 0;   // pitchBytes * height
  uint64_t totalBytes = 0;   // frameBytes * bufferCount
};

// Computes and validates buffer geometry. pixelPitch == 0 means width.
// Rejects zero/invalid dimensions, buffer counts outside 1..8 and overflow.
bool computePs4VideoOutBufferLayout(uint32_t width, uint32_t height,
                                    uint32_t bufferCount, uint32_t pixelPitch,
                                    Ps4VideoOutBufferLayout* out,
                                    std::string* error);

// OpenOrbis graphics sample pixel encoding:
//   0x80000000 + (r << 16) + (g << 8) + b
uint32_t packRgba8ToPs4VideoOutWord(uint8_t r, uint8_t g, uint8_t b) noexcept;

// Converts tightly/strided RGBA8 rows (R,G,B,A bytes) to 32-bit VideoOut words
// using dstPitchPixels words per destination row. padding pixels are untouched.
void convertRgba8ToPs4VideoOutWords(const uint8_t* src, uint32_t width,
                                    uint32_t height, uint32_t srcStrideBytes,
                                    uint32_t* dst,
                                    uint32_t dstPitchPixels) noexcept;

// Monotonic microsecond clock used for wait/stall timeouts.
class Ps4VideoClock {
 public:
  virtual ~Ps4VideoClock() = default;
  virtual uint64_t nowMicros() = 0;
  virtual void sleepMicros(uint32_t microseconds) = 0;
};

// Abstract binding of the OpenOrbis VideoOut/GNM calls used by the presenter.
// Argument order and semantics mirror include/orbis/VideoOut.h and GnmDriver.h.
class Ps4VideoOutDevice {
 public:
  virtual ~Ps4VideoOutDevice() = default;
  // sceVideoOutOpen(userId, busId, 0, nullptr) -> handle or negative rc.
  virtual int32_t open(int32_t userId, int32_t busId, int32_t mode,
                       const void* param) = 0;
  // sceVideoOutClose(handle) -> 0 on success.
  virtual int32_t close(int32_t handle) = 0;
  // sceVideoOutSetBufferAttribute(&attr, format, tmode, aspect, width,
  //                               height, pixelPitch); void in OpenOrbis.
  virtual int32_t setBufferAttribute(
      const Ps4VideoOutBufferAttribute& attr) = 0;
  // sceVideoOutRegisterBuffers(handle, index, buffers, count, &attr) -> 0.
  virtual int32_t registerBuffers(
      int32_t handle, int32_t index, void* const* buffers, int32_t count,
      const Ps4VideoOutBufferAttribute& attr) = 0;
  // sceVideoOutUnregisterBuffers(handle, index) -> 0.
  virtual int32_t unregisterBuffers(int32_t handle, int32_t index) = 0;
  // sceVideoOutSubmitFlip(handle, bufferIndex, flipType, flipArg).
  virtual int32_t submitFlip(int32_t handle, int32_t bufferIndex,
                             uint32_t flipType, int64_t flipArg) = 0;
  // sceVideoOutSetFlipRate(handle, flipRate) -> 0 / negative rc.
  virtual int32_t setFlipRate(int32_t handle, int32_t flipRate) = 0;
  // sceVideoOutGetFlipStatus(handle, &status) -> 0 / negative rc.
  virtual int32_t getFlipStatus(int32_t handle, Ps4FlipStatus* status) = 0;
  // sceVideoOutIsFlipPending(handle) -> pending count or negative rc.
  virtual int32_t isFlipPending(int32_t handle) = 0;
  // sceGnmSubmitDone() -> 0 / negative rc; called right after every flip.
  virtual int32_t submitDone() = 0;
};

struct Ps4VideoOutStats {
  uint64_t openCount = 0;
  uint64_t openFailures = 0;
  uint64_t closeCount = 0;
  uint64_t framesPresented = 0;
  uint64_t heldFrames = 0;
  uint64_t flipsSubmitted = 0;
  uint64_t flipsCompleted = 0;
  uint64_t statusPolls = 0;
  uint64_t waitSleeps = 0;
  uint64_t bufferWaitTimeouts = 0;
  uint64_t flipStalls = 0;
  uint64_t submitFailures = 0;
  uint64_t submitDoneFailures = 0;
  uint64_t statusFailures = 0;
  uint64_t failClosedEvents = 0;
  uint64_t bytesCopied = 0;
  uint64_t pixelsConverted = 0;
};

// Device-agnostic triple-buffer VideoOut surface state machine.
class Ps4VideoOutSurface {
 public:
  Ps4VideoOutSurface() = default;
  ~Ps4VideoOutSurface();
  Ps4VideoOutSurface(const Ps4VideoOutSurface&) = delete;
  Ps4VideoOutSurface& operator=(const Ps4VideoOutSurface&) = delete;

  // Opens VideoOut, configures and registers buffers, sets flip rate. On
  // failure returns false with *error and leaves no resources open.
  bool open(const Ps4VideoOutConfig& config, Ps4VideoOutDevice* device,
            Ps4VideoClock* clock, void* const* buffers, std::string* error);

  // Idempotent teardown: unregisters buffers and closes the VideoOut handle.
  void close();

  // Converts one RGBA8 frame into a free buffer and submits a vsync flip.
  // Frame dimensions must match the configured surface. Validation errors
  // leave the surface open; device/timeout errors fail closed (releases the
  // VideoOut handle and buffers).
  bool presentRgba(const VideoFrameView& frame, std::string* error);

  // Re-flips the last presented buffer to hold it (pause/end). Waits for the
  // prior flip on that buffer to complete and queue room; does not rewrite it.
  bool holdLastFrame(std::string* error);

  bool isOpen() const noexcept { return open_; }
  bool failed() const noexcept { return failed_; }
  const std::string& lastError() const noexcept { return lastError_; }
  const Ps4VideoOutConfig& config() const noexcept { return config_; }
  const Ps4VideoOutBufferLayout& layout() const noexcept { return layout_; }
  const Ps4VideoOutStats& stats() const noexcept { return stats_; }
  int32_t handle() const noexcept { return handle_; }
  uint32_t pendingFlipCount() const noexcept {
    return static_cast<uint32_t>(pending_.size());
  }
  bool hasPresented() const noexcept { return hasPresented_; }
  uint32_t lastPresentedSlot() const noexcept { return lastPresentedSlot_; }
  int32_t currentBuffer() const noexcept { return currentBuffer_; }
  uint64_t completedFlips() const noexcept { return completedFlips_; }
  int64_t lastFlipArg() const noexcept { return lastFlipArg_; }
  void* bufferData(uint32_t index) const;

 private:
  struct PendingFlip {
    uint32_t slot = 0;
    int64_t arg = 0;
  };

  bool acquireSlot(uint32_t slot, bool allowCurrentSlot, std::string* error);
  bool submitFlipForSlot(uint32_t slot, const char* operation,
                         std::string* error);
  void processStatus(const Ps4FlipStatus& status, uint64_t nowMicros);
  bool failClosed(const std::string& message, std::string* error);
  void releaseDevice();
  bool slotPending(uint32_t slot) const noexcept;

  Ps4VideoOutConfig config_;
  Ps4VideoOutBufferLayout layout_;
  Ps4VideoOutDevice* device_ = nullptr;
  Ps4VideoClock* clock_ = nullptr;
  std::vector<void*> buffers_;
  bool open_ = false;
  bool failed_ = false;
  bool registered_ = false;
  int32_t handle_ = -1;
  std::string lastError_;
  Ps4VideoOutStats stats_;
  std::deque<PendingFlip> pending_;
  uint64_t lastStatusNum_ = 0;
  uint64_t completedFlips_ = 0;
  int32_t currentBuffer_ = -1;
  int64_t lastFlipArg_ = 0;
  int64_t nextFlipArg_ = 1;
  uint32_t nextSlot_ = 0;
  bool hasPresented_ = false;
  uint32_t lastPresentedSlot_ = 0;
  uint64_t lastProgressMicros_ = 0;
};

// Buffer memory provider for VideoOut scanout buffers. PS4 uses
// OrbisDirectMemoryAllocator (ps4_videoout_orbis.h, 2 MiB aligned garlic
// direct memory per OpenOrbis samples/_common/graphics.cpp); host tests use
// HeapPs4VideoOutBufferAllocator.
class Ps4VideoOutBufferAllocator {
 public:
  virtual ~Ps4VideoOutBufferAllocator() = default;
  virtual bool allocate(uint32_t width, uint32_t height, uint32_t bufferCount,
                        uint64_t frameBytes, std::vector<void*>* outBuffers,
                        std::string* error) = 0;
  virtual void release(const std::vector<void*>& buffers) = 0;
};

class HeapPs4VideoOutBufferAllocator final : public Ps4VideoOutBufferAllocator {
 public:
  ~HeapPs4VideoOutBufferAllocator() override;
  bool allocate(uint32_t width, uint32_t height, uint32_t bufferCount,
                uint64_t frameBytes, std::vector<void*>* outBuffers,
                std::string* error) override;
  void release(const std::vector<void*>& buffers) override;
  uint64_t liveBytes() const noexcept { return liveBytes_; }

 private:
  uint8_t* ownedBlock_ = nullptr;
  uint64_t liveBytes_ = 0;
};

struct Ps4VideoOutUploaderStats {
  uint64_t uploads = 0;
  uint64_t uploadedFrames = 0;
  uint64_t failedUploads = 0;
  uint64_t surfacesOpened = 0;
  uint64_t surfacesClosed = 0;
  uint64_t videoCloses = 0;
  uint64_t bufferAllocations = 0;
  uint64_t bufferReleases = 0;
  uint64_t bytesCleared = 0;
  uint64_t geometryReopens = 0;
};

// VideoFrameUploader implementation for PS4 fullscreen FMV presentation.
// Lazily allocates/opens a VideoOut surface sized to the first frame (or an
// explicit openSurface call); handles resolution changes by tearing down and
// reopening; clears buffers to black on open to avoid stale letterbox pixels;
// releases all device/buffer resources on onVideoClosed() or on fail-closed.
class Ps4VideoOutUploader final : public VideoFrameUploader {
 public:
  Ps4VideoOutUploader(Ps4VideoOutDevice* device, Ps4VideoClock* clock,
                      Ps4VideoOutBufferAllocator* allocator,
                      const Ps4VideoOutConfig& config = Ps4VideoOutConfig{});
  ~Ps4VideoOutUploader() override;

  bool openSurface(uint32_t width, uint32_t height, std::string* error);
  void closeSurface();
  bool upload(const VideoFrameView& frame, std::string* error) override;
  void onVideoClosed() override;

  bool isOpen() const noexcept { return open_; }
  uint32_t surfaceWidth() const noexcept { return width_; }
  uint32_t surfaceHeight() const noexcept { return height_; }
  const Ps4VideoOutConfig& config() const noexcept { return config_; }
  const Ps4VideoOutSurface& surface() const noexcept { return surface_; }
  const Ps4VideoOutUploaderStats& stats() const noexcept { return stats_; }
  uint64_t uploadCount() const noexcept { return stats_.uploads; }

 private:
  void releaseBuffers();
  void clearBuffers();

  Ps4VideoOutDevice* device_ = nullptr;
  Ps4VideoClock* clock_ = nullptr;
  HeapPs4VideoOutBufferAllocator fallbackAllocator_;
  Ps4VideoOutBufferAllocator* allocator_ = nullptr;
  Ps4VideoOutConfig config_;
  Ps4VideoOutSurface surface_;
  std::vector<void*> buffers_;
  bool open_ = false;
  uint32_t width_ = 0;
  uint32_t height_ = 0;
  Ps4VideoOutBufferLayout layout_;
  Ps4VideoOutUploaderStats stats_;
};

}  // namespace dg::video
