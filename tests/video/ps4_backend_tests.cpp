// Host tests for PS4 decode backend selection, FFmpeg hook contract/config,
// the heap VideoOut allocator, the Ps4VideoOutUploader lifecycle and the
// mirror of OpenOrbis VideoOut struct layouts/constants.
#include <array>
#include <cstddef>
#include <cstdint>
#include <cstdlib>
#include <limits>
#include <memory>
#include <string>
#include <vector>

#include "ps4_decode_hook.h"
#include "ps4_ffmpeg_hook.h"
#include "ps4_timing.h"
#include "ps4_video_decoder_selection.h"
#include "ps4_video_test_support.h"
#include "ps4_videoout.h"

namespace {
using namespace dg::video;
using namespace dg::video::test;

bool contains(const std::string& text, const char* needle) {
  return text.find(needle) != std::string::npos;
}

class FakeAllocator final : public Ps4VideoOutBufferAllocator {
 public:
  enum class Mode { Good, FailAllocate, WrongCount, NullBuffer };

  Mode mode = Mode::Good;
  int allocateCalls = 0;
  int releaseCalls = 0;
  std::vector<std::unique_ptr<uint8_t[]>> blocks;

  bool allocate(uint32_t /*width*/, uint32_t /*height*/, uint32_t bufferCount,
                uint64_t frameBytes, std::vector<void*>* outBuffers,
                std::string* error) override {
    ++allocateCalls;
    outBuffers->clear();
    if (mode == Mode::FailAllocate) {
      if (error != nullptr) {
        *error = "fake allocation failure";
      }
      return false;
    }
    const uint32_t count =
        mode == Mode::WrongCount ? bufferCount - 1u : bufferCount;
    for (uint32_t i = 0; i < count; ++i) {
      if (mode == Mode::NullBuffer && i == 0u) {
        outBuffers->push_back(nullptr);
        continue;
      }
      blocks.emplace_back(new uint8_t[static_cast<size_t>(frameBytes)]);
      outBuffers->push_back(blocks.back().get());
    }
    return true;
  }

  void release(const std::vector<void*>& buffers) override {
    ++releaseCalls;
    for (void* p : buffers) {
      if (p == nullptr) {
        continue;
      }
      for (auto it = blocks.begin(); it != blocks.end(); ++it) {
        if (it->get() == p) {
          blocks.erase(it);
          break;
        }
      }
    }
  }
};

}  // namespace

void testPs4DecoderSelectionPolicy() {
  CHECK(std::string(ps4DecodeBackendName(Ps4DecodeBackend::Unavailable)) ==
        "unavailable");
  CHECK(std::string(ps4DecodeBackendName(Ps4DecodeBackend::Auto)) == "auto");
  CHECK(std::string(ps4DecodeBackendName(Ps4DecodeBackend::SoftwareFfmpeg)) ==
        "software-ffmpeg");
  CHECK(std::string(ps4DecodeBackendName(Ps4DecodeBackend::HardwareVideodec2)) ==
        "hardware-videodec2");
  CHECK(std::string(ps4DecodeBackendName(Ps4DecodeBackend::AvPlayer)) ==
        "avplayer");
  CHECK(std::string(ps4DecodeBackendName(static_cast<Ps4DecodeBackend>(77))) ==
        "unknown");

  Ps4VideoBackendAvailability none;
  none.softwareDetail = "sw-detail";
  none.hardwareDetail = "hw-detail";
  none.avPlayerDetail = "av-detail";

  // Auto with nothing available.
  Ps4DecodeSelection sel =
      selectPs4DecodeBackend(Ps4DecodeBackend::Auto, none, true);
  CHECK(sel.backend == Ps4DecodeBackend::Unavailable);
  CHECK(!sel.usedFallback);
  CHECK(contains(sel.reason, "no PS4 decode backend available"));

  // Auto with software only -> software.
  Ps4VideoBackendAvailability sw = none;
  sw.softwareFfmpeg = true;
  sel = selectPs4DecodeBackend(Ps4DecodeBackend::Auto, sw, true);
  CHECK(sel.backend == Ps4DecodeBackend::SoftwareFfmpeg);
  CHECK(!sel.usedFallback);
  CHECK(contains(sel.reason, "auto selected software-ffmpeg"));
  CHECK(contains(sel.reason, "sw-detail"));
  CHECK(contains(sel.reason, "hw-detail"));

  // Auto prefers hardware only when it is actually available.
  Ps4VideoBackendAvailability both = sw;
  both.hardwareVideodec2 = true;
  sel = selectPs4DecodeBackend(Ps4DecodeBackend::Auto, both, true);
  CHECK(sel.backend == Ps4DecodeBackend::HardwareVideodec2);
  CHECK(!sel.usedFallback);
  CHECK(contains(sel.reason, "auto selected hardware-videodec2"));
  CHECK(contains(sel.reason, "hw-detail"));

  // Auto never upgrades to hardware when only software is available, and
  // never selects AvPlayer even if a test advertises it.
  Ps4VideoBackendAvailability avOnly = none;
  avOnly.avPlayer = true;
  sel = selectPs4DecodeBackend(Ps4DecodeBackend::Auto, avOnly, true);
  CHECK(sel.backend == Ps4DecodeBackend::Unavailable);
  CHECK(contains(sel.reason, "no PS4 decode backend available"));

  // Explicit software request never silently upgrades to hardware.
  sel = selectPs4DecodeBackend(Ps4DecodeBackend::SoftwareFfmpeg, both, true);
  CHECK(sel.backend == Ps4DecodeBackend::SoftwareFfmpeg);
  CHECK(!sel.usedFallback);
  CHECK(contains(sel.reason, "explicit software-ffmpeg request is available"));
  sel = selectPs4DecodeBackend(Ps4DecodeBackend::SoftwareFfmpeg, none, true);
  CHECK(sel.backend == Ps4DecodeBackend::Unavailable);
  CHECK(contains(sel.reason,
                 "software-ffmpeg decoder was requested but is not "
                 "built/available"));
  CHECK(contains(sel.reason, "sw-detail"));

  // Explicit hardware request succeeds when available.
  sel = selectPs4DecodeBackend(Ps4DecodeBackend::HardwareVideodec2, both,
                               false);
  CHECK(sel.backend == Ps4DecodeBackend::HardwareVideodec2);
  CHECK(!sel.usedFallback);
  CHECK(contains(sel.reason, "explicit hardware-videodec2 request"));

  // Hardware unavailable + software available -> configurable fallback.
  Ps4VideoBackendAvailability hwMissing = sw;
  hwMissing.hardwareDetail = "hw-unproven";
  sel = selectPs4DecodeBackend(Ps4DecodeBackend::HardwareVideodec2, hwMissing,
                               true);
  CHECK(sel.backend == Ps4DecodeBackend::SoftwareFfmpeg);
  CHECK(sel.usedFallback);
  CHECK(contains(sel.reason, "fell back to software-ffmpeg"));
  CHECK(contains(sel.reason, "hw-unproven"));
  sel = selectPs4DecodeBackend(Ps4DecodeBackend::HardwareVideodec2, hwMissing,
                               false);
  CHECK(sel.backend == Ps4DecodeBackend::Unavailable);
  CHECK(!sel.usedFallback);
  CHECK(contains(sel.reason, "software fallback was disabled by the caller"));
  CHECK(contains(sel.reason, "hw-unproven"));

  // Hardware unavailable + software unavailable -> Unavailable either way.
  sel = selectPs4DecodeBackend(Ps4DecodeBackend::HardwareVideodec2, none, true);
  CHECK(sel.backend == Ps4DecodeBackend::Unavailable);
  CHECK(!sel.usedFallback);
  CHECK(contains(sel.reason, "software-ffmpeg is not available"));
  CHECK(contains(sel.reason, "hw-detail"));

  // AvPlayer is rejected by default and only honoured with explicit proof.
  sel = selectPs4DecodeBackend(Ps4DecodeBackend::AvPlayer, none, true);
  CHECK(sel.backend == Ps4DecodeBackend::Unavailable);
  CHECK(contains(sel.reason, "sceAvPlayer rejected"));
  CHECK(contains(sel.reason, "0 decoded frames"));
  CHECK(contains(sel.reason, "av-detail"));
  sel = selectPs4DecodeBackend(Ps4DecodeBackend::AvPlayer, avOnly, true);
  CHECK(sel.backend == Ps4DecodeBackend::AvPlayer);
  CHECK(contains(sel.reason, "explicit sceAvPlayer request"));

  // Invalid request enum.
  sel = selectPs4DecodeBackend(static_cast<Ps4DecodeBackend>(77), none, true);
  CHECK(sel.backend == Ps4DecodeBackend::Unavailable);
  CHECK(sel.reason == "invalid decode backend request");
}

void testPs4DecodeHookSelectionAndFallback() {
  const bool ffmpeg = ps4FfmpegHookCompiled();

  // Without a compiled software decoder the default factory returns nullptr
  // (no hook object that cannot decode). When FFmpeg is compiled in, the
  // default factory resolves through the selection policy to that real
  // software decoder.
  std::unique_ptr<Ps4VideoDecodeHook> defaultHook = createPs4VideoDecodeHook();
  if (!ffmpeg) {
    CHECK(defaultHook == nullptr);
  } else {
    CHECK(defaultHook != nullptr);
    if (defaultHook != nullptr) {
      CHECK(std::string(defaultHook->backendName()) ==
            "ps4-ffmpeg-software-decode");
      const Ps4DecodeCapabilities caps = defaultHook->queryCapabilities();
      CHECK(!caps.hardwareDecodeAvailable);
      CHECK(caps.softwareDecodeAvailable);
      CHECK(caps.supportsSeek);
      CHECK(caps.outputsRgba8);
      CHECK(!defaultHook->isOpen());
      Ps4DecoderConfig config;
      config.streamUri = "asset://Movies/intro.dgfv";
      VideoInfo info;
      info.width = 99;
      std::string error;
      CHECK(!defaultHook->open(config, &info, &error));
      CHECK(info.width == 0u);
      CHECK(contains(error, "asset://"));
      std::vector<uint8_t> rgba;
      CHECK(!defaultHook->readFrame(0, rgba, &error));
      CHECK(contains(error, "not open"));
      defaultHook->close();
      CHECK(!defaultHook->isOpen());
    }
  }

  const Ps4VideoBackendAvailability availability =
      queryPs4VideoBackendAvailability();
  CHECK(availability.softwareFfmpeg == ffmpeg);
  CHECK(!availability.hardwareVideodec2);
  CHECK(!availability.avPlayer);
  if (ffmpeg) {
    CHECK(contains(availability.softwareDetail, "FFmpeg"));
    CHECK(contains(availability.softwareDetail, "DG_VIDEO_ENABLE_FFMPEG=ON"));
  } else {
    CHECK(contains(availability.softwareDetail, "FFmpeg"));
    CHECK(contains(availability.softwareDetail, "not compiled"));
  }
  CHECK(contains(availability.hardwareDetail, "sceVideodec2"));
  CHECK(contains(availability.hardwareDetail, "GoldHEN"));
  CHECK(contains(availability.avPlayerDetail, "sceAvPlayer"));
  CHECK(contains(availability.avPlayerDetail, "0 decoded frames"));

  // Explicit AvPlayer selection is always rejected into a diagnostic hook.
  {
    std::unique_ptr<Ps4VideoDecodeHook> hook =
        createPs4VideoDecodeHook(Ps4DecodeBackend::AvPlayer, true);
    CHECK(hook != nullptr);
    if (hook != nullptr) {
      CHECK(std::string(hook->backendName()) == "ps4-decode-hook-unresolved");
      const Ps4DecodeCapabilities caps = hook->queryCapabilities();
      CHECK(!caps.hardwareDecodeAvailable);
      CHECK(!caps.softwareDecodeAvailable);
      CHECK(!caps.supportsSeek);
      CHECK(caps.outputsRgba8);
      CHECK(contains(caps.detail, "no PS4 decode backend available"));
      CHECK(contains(caps.detail, "sceAvPlayer rejected"));
      VideoInfo info;
      info.height = 55;
      std::string error;
      Ps4DecoderConfig config;
      config.streamUri = "asset://Movies/intro.dgfv";
      CHECK(!hook->open(config, &info, &error));
      CHECK(info.height == 0u);
      CHECK(contains(error, "PS4 video decode unavailable"));
      CHECK(contains(error, "sceAvPlayer rejected"));
      std::vector<uint8_t> rgba;
      CHECK(!hook->readFrame(0, rgba, &error));
      CHECK(contains(error, "not open"));
      hook->close();
    }
  }

  // Hardware requested with fallback disabled never yields FFmpeg.
  {
    std::unique_ptr<Ps4VideoDecodeHook> hook =
        createPs4VideoDecodeHook(Ps4DecodeBackend::HardwareVideodec2, false);
    CHECK(hook != nullptr);
    if (hook != nullptr) {
      CHECK(std::string(hook->backendName()) == "ps4-decode-hook-unresolved");
      CHECK(contains(hook->queryCapabilities().detail,
                     "hardware-videodec2 unavailable/unproven"));
      if (ffmpeg) {
        CHECK(contains(hook->queryCapabilities().detail,
                       "fallback was disabled"));
      } else {
        CHECK(contains(hook->queryCapabilities().detail,
                       "software-ffmpeg is not available"));
      }
    }
  }

  // Hardware requested with fallback enabled -> FFmpeg when compiled in.
  {
    std::unique_ptr<Ps4VideoDecodeHook> hook =
        createPs4VideoDecodeHook(Ps4DecodeBackend::HardwareVideodec2, true);
    CHECK(hook != nullptr);
    if (hook != nullptr) {
      if (ffmpeg) {
        CHECK(std::string(hook->backendName()) == "ps4-ffmpeg-software-decode");
        const Ps4DecodeCapabilities caps = hook->queryCapabilities();
        CHECK(caps.softwareDecodeAvailable);
        CHECK(!caps.hardwareDecodeAvailable);
        CHECK(caps.supportsSeek);
        CHECK(caps.outputsRgba8);
        CHECK(contains(caps.detail, "FFmpeg"));
      } else {
        CHECK(std::string(hook->backendName()) ==
              "ps4-decode-hook-unresolved");
        CHECK(contains(hook->queryCapabilities().detail,
                       "software-ffmpeg is not available"));
      }
    }
  }

  // Explicit software, Auto and invalid enum requests.
  {
    std::unique_ptr<Ps4VideoDecodeHook> sw =
        createPs4VideoDecodeHook(Ps4DecodeBackend::SoftwareFfmpeg);
    CHECK(sw != nullptr);
    if (sw != nullptr) {
      CHECK(std::string(sw->backendName()) ==
            (ffmpeg ? "ps4-ffmpeg-software-decode"
                    : "ps4-decode-hook-unresolved"));
      if (!ffmpeg) {
        CHECK(contains(sw->queryCapabilities().detail,
                       "not built/available"));
      }
    }
    std::unique_ptr<Ps4VideoDecodeHook> automatic =
        createPs4VideoDecodeHook(Ps4DecodeBackend::Auto, true);
    CHECK(automatic != nullptr);
    if (automatic != nullptr) {
      CHECK(std::string(automatic->backendName()) ==
            (ffmpeg ? "ps4-ffmpeg-software-decode"
                    : "ps4-decode-hook-unresolved"));
      if (!ffmpeg) {
        CHECK(contains(automatic->queryCapabilities().detail,
                       "no PS4 decode backend available"));
      }
    }
    std::unique_ptr<Ps4VideoDecodeHook> invalid = createPs4VideoDecodeHook(
        static_cast<Ps4DecodeBackend>(77), true);
    CHECK(invalid != nullptr);
    if (invalid != nullptr) {
      CHECK(std::string(invalid->backendName()) ==
            "ps4-decode-hook-unresolved");
      CHECK(contains(invalid->queryCapabilities().detail,
                     "invalid decode backend request"));
    }
  }
}

void testPs4FfmpegHookConfigContract() {
  const bool ffmpeg = ps4FfmpegHookCompiled();
  CHECK(ffmpeg == queryPs4VideoBackendAvailability().softwareFfmpeg);

  std::unique_ptr<Ps4VideoDecodeHook> hook = createPs4FfmpegDecodeHook();
  if (!ffmpeg) {
    CHECK(hook == nullptr);
    return;
  }
  CHECK(hook != nullptr);
  if (hook == nullptr) {
    return;
  }
  CHECK(std::string(hook->backendName()) == "ps4-ffmpeg-software-decode");
  const Ps4DecodeCapabilities caps = hook->queryCapabilities();
  CHECK(caps.softwareDecodeAvailable);
  CHECK(!caps.hardwareDecodeAvailable);
  CHECK(caps.supportsSeek);
  CHECK(caps.outputsRgba8);
  CHECK(contains(caps.detail, "FFmpeg"));
  CHECK(contains(caps.detail, "RGBA8"));
  CHECK(contains(caps.detail, "sceVideodec2"));

  std::string error;
  VideoInfo info;
  Ps4DecoderConfig cfg;
  cfg.streamUri = "C:/definitely/not/here/movie.mp4";

  cfg.outputFormat = static_cast<PixelFormat>(9);
  CHECK(!hook->open(cfg, &info, &error));
  CHECK(contains(error, "RGBA8"));
  cfg.outputFormat = PixelFormat::Rgba8;

  cfg.streamUri.clear();
  CHECK(!hook->open(cfg, &info, &error));
  CHECK(contains(error, "non-empty stream path"));
  cfg.streamUri = "asset://Movies/intro.dgfv";
  CHECK(!hook->open(cfg, &info, &error));
  CHECK(contains(error, "asset://"));
  cfg.streamUri = "C:/definitely/not/here/movie.mp4";

  cfg.outputWidth = 1280;
  cfg.outputHeight = 0;
  CHECK(!hook->open(cfg, &info, &error));
  CHECK(contains(error, "both be set or both zero"));
  cfg.outputWidth = 9000;
  cfg.outputHeight = 720;
  CHECK(!hook->open(cfg, &info, &error));
  CHECK(contains(error, "8192"));
  cfg.outputWidth = 0;
  cfg.outputHeight = 0;

  info.width = 123;
  CHECK(!hook->open(cfg, &info, &error));
  CHECK(contains(error, "avformat_open_input failed"));
  CHECK(contains(error, "movie.mp4"));
  CHECK(info.width == 0u);
  CHECK(!hook->isOpen());

  std::vector<uint8_t> rgba;
  CHECK(!hook->readFrame(0, rgba, &error));
  CHECK(contains(error, "not open"));
  hook->close();
  CHECK(!hook->isOpen());

  // Optional end-to-end decode when the environment supplies a test clip
  // (e.g. a host-derived 720p H.264 movie). Skipped when unset.
  const char* media = std::getenv("DG_VIDEO_FFMPEG_TEST_MEDIA");
  if (media != nullptr && media[0] != '\0') {
    Ps4DecoderConfig real;
    real.streamUri = media;
    real.outputWidth = 1280;
    real.outputHeight = 720;
    error.clear();
    VideoInfo realInfo;
    const bool opened = hook->open(real, &realInfo, &error);
    CHECK_MSG(opened, error);
    if (opened) {
      CHECK(realInfo.valid());
      CHECK(realInfo.width == 1280u);
      CHECK(realInfo.height == 720u);
      CHECK(realInfo.frameCount >= 2u);
      CHECK(realInfo.fps > 0.0);
      std::vector<uint8_t> f0;
      CHECK_MSG(hook->readFrame(0, f0, &error), error);
      CHECK(f0.size() == static_cast<size_t>(1280u * 720u * 4u));
      std::vector<uint8_t> f0Again;
      CHECK_MSG(hook->readFrame(0, f0Again, &error), error);
      CHECK(f0Again == f0);
      std::vector<uint8_t> f1;
      CHECK_MSG(hook->readFrame(1, f1, &error), error);
      CHECK(f1.size() == f0.size());
      std::vector<uint8_t> last;
      CHECK_MSG(hook->readFrame(realInfo.frameCount - 1, last, &error), error);
      CHECK(last.size() == f0.size());
      std::vector<uint8_t> outOfRange;
      CHECK(!hook->readFrame(realInfo.frameCount, outOfRange, &error));
      CHECK(contains(error, "out of range"));
      hook->close();
      CHECK(!hook->isOpen());
      CHECK(!hook->readFrame(0, outOfRange, &error));
      CHECK(contains(error, "not open"));
    }
  }
}

void testPs4HeapAllocator() {
  HeapPs4VideoOutBufferAllocator alloc;
  CHECK(alloc.liveBytes() == 0u);
  std::vector<void*> buffers;
  std::string error;

  CHECK(!alloc.allocate(4, 2, 3, 32, nullptr, &error));
  CHECK(contains(error, "null"));
  CHECK(!alloc.allocate(4, 2, 0, 32, &buffers, &error));
  CHECK(contains(error, "nonzero"));
  CHECK(!alloc.allocate(4, 2, 3, 0, &buffers, &error));
  CHECK(!alloc.allocate(4, 2, 3,
                        std::numeric_limits<uint64_t>::max() / 2u + 1u,
                        &buffers, &error));
  CHECK(contains(error, "overflows"));
  CHECK(buffers.empty());

  CHECK(alloc.allocate(4, 2, 3, 32, &buffers, &error));
  CHECK(buffers.size() == 3u);
  CHECK(alloc.liveBytes() == 96u);
  const uint8_t* base = static_cast<const uint8_t*>(buffers[0]);
  CHECK(static_cast<const uint8_t*>(buffers[1]) == base + 32);
  CHECK(static_cast<const uint8_t*>(buffers[2]) == base + 64);

  std::vector<void*> second;
  CHECK(!alloc.allocate(4, 2, 3, 32, &second, &error));
  CHECK(contains(error, "already owns"));
  CHECK(second.empty());
  CHECK(alloc.liveBytes() == 96u);

  // Releasing unrelated/empty pointer sets is ignored.
  alloc.release({});
  std::vector<void*> wrong = {reinterpret_cast<void*>(0x1234)};
  alloc.release(wrong);
  CHECK(alloc.liveBytes() == 96u);

  alloc.release(buffers);
  CHECK(alloc.liveBytes() == 0u);
  alloc.release(buffers);  // second release is a no-op
  CHECK(alloc.liveBytes() == 0u);

  // Reuse after release works; destructor cleans up an owned block.
  CHECK(alloc.allocate(16, 16, 3, 1024, &buffers, &error));
  CHECK(alloc.liveBytes() == 3072u);
}

void testPs4VideoOutOpenOrbisAbiMirror() {
  CHECK(kPs4VideoOutUserMain == 0xFFu);
  CHECK(kPs4VideoOutBusMain == 0);
  CHECK(kPs4VideoOutFlipVsync == 1u);
  CHECK(kPs4VideoOutFlipHsync == 2u);
  CHECK(kPs4VideoOutFlip60Hz == 0);
  CHECK(kPs4VideoOutFlip30Hz == 1);
  CHECK(kPs4VideoOutFlip20Hz == 2);
  CHECK(kPs4VideoOutTilingTile == 0u);
  CHECK(kPs4VideoOutTilingLinear == 1u);
  CHECK(kPs4VideoOutAspect16x9 == 0u);
  CHECK(kPs4VideoOutPixelFormatLinear32 == 0x80000000u);
  CHECK(kPs4VideoOutPixelFormatA8B8G8R8Srgb == 0x80002200u);

  CHECK(sizeof(Ps4VideoOutBufferAttribute) == 40u);
  CHECK(offsetof(Ps4VideoOutBufferAttribute, format) == 0u);
  CHECK(offsetof(Ps4VideoOutBufferAttribute, tmode) == 4u);
  CHECK(offsetof(Ps4VideoOutBufferAttribute, aspect) == 8u);
  CHECK(offsetof(Ps4VideoOutBufferAttribute, width) == 12u);
  CHECK(offsetof(Ps4VideoOutBufferAttribute, height) == 16u);
  CHECK(offsetof(Ps4VideoOutBufferAttribute, pixelPitch) == 20u);
  CHECK(offsetof(Ps4VideoOutBufferAttribute, reserved) == 24u);

  CHECK(sizeof(Ps4FlipStatus) == 64u);
  CHECK(offsetof(Ps4FlipStatus, num) == 0u);
  CHECK(offsetof(Ps4FlipStatus, ptime) == 8u);
  CHECK(offsetof(Ps4FlipStatus, stime) == 16u);
  CHECK(offsetof(Ps4FlipStatus, flipArg) == 24u);
  CHECK(offsetof(Ps4FlipStatus, reserved) == 32u);
  CHECK(offsetof(Ps4FlipStatus, numGpuFlipPending) == 48u);
  CHECK(offsetof(Ps4FlipStatus, numFlipPending) == 52u);
  CHECK(offsetof(Ps4FlipStatus, currentBuffer) == 56u);
  CHECK(offsetof(Ps4FlipStatus, reserved1) == 60u);

  Ps4VideoOutConfig defaults;
  CHECK(defaults.width == 1280u);
  CHECK(defaults.height == 720u);
  CHECK(defaults.bufferCount == 3u);
  CHECK(defaults.format == static_cast<int32_t>(kPs4VideoOutPixelFormatLinear32));
  CHECK(defaults.tilingMode == kPs4VideoOutTilingLinear);
  CHECK(defaults.aspectRatio == kPs4VideoOutAspect16x9);
  CHECK(defaults.flipType == kPs4VideoOutFlipVsync);
  CHECK(defaults.flipRate == kPs4VideoOutFlip60Hz);
  CHECK(defaults.userId == static_cast<int32_t>(kPs4VideoOutUserMain));
  CHECK(defaults.busId == kPs4VideoOutBusMain);
  CHECK(defaults.maxPendingFlips == 2u);
  CHECK(defaults.clearBuffersOnOpen);
}

void testPs4VideoOutUploaderLifecycle() {
  FakeClock clock;
  FakeVideoOutDevice dev;
  HeapPs4VideoOutBufferAllocator alloc;
  Ps4VideoOutConfig config;
  config.width = 4;
  config.height = 2;
  Ps4VideoOutUploader uploader(&dev, &clock, &alloc, config);
  CHECK(!uploader.isOpen());
  CHECK(uploader.uploadCount() == 0u);
  CHECK(uploader.surfaceWidth() == 0u);
  CHECK(uploader.surfaceHeight() == 0u);

  std::string error;
  const std::vector<uint8_t> frame0 = makeRgba(4, 2, 0);
  const VideoFrameView view0 = makeView(frame0, 4, 2, 0);

  VideoFrameView bad = view0;
  bad.data = nullptr;
  CHECK(!uploader.upload(bad, &error));
  CHECK(contains(error, "null"));
  bad = view0;
  bad.width = 0;
  bad.height = 0;
  CHECK(!uploader.upload(bad, &error));
  CHECK(contains(error, "positive"));
  bad = view0;
  bad.format = static_cast<PixelFormat>(5);
  CHECK(!uploader.upload(bad, &error));
  CHECK(contains(error, "RGBA8"));
  bad = view0;
  bad.stride = 8;
  CHECK(!uploader.upload(bad, &error));
  CHECK(contains(error, "stride"));
  bad = view0;
  bad.sizeBytes = 8;
  CHECK(!uploader.upload(bad, &error));
  CHECK(contains(error, "size"));
  CHECK(uploader.stats().failedUploads == 5u);
  CHECK(uploader.stats().uploads == 0u);
  CHECK(dev.openCalls == 0);
  CHECK(alloc.liveBytes() == 0u);

  // First valid upload lazily allocates, opens, clears and presents.
  error.clear();
  CHECK_MSG(uploader.upload(view0, &error), error);
  CHECK(uploader.isOpen());
  CHECK(uploader.surfaceWidth() == 4u);
  CHECK(uploader.surfaceHeight() == 2u);
  CHECK(dev.openCalls == 1);
  CHECK(dev.registerCalls == 1);
  CHECK(uploader.stats().surfacesOpened == 1u);
  CHECK(uploader.stats().bufferAllocations == 1u);
  CHECK(uploader.stats().bufferReleases == 0u);
  CHECK(uploader.stats().surfacesClosed == 0u);
  CHECK(uploader.stats().uploads == 1u);
  CHECK(uploader.stats().uploadedFrames == 1u);
  CHECK(uploader.stats().bytesCleared == 96u);
  CHECK(alloc.liveBytes() == 96u);
  CHECK(uploader.surface().isOpen());
  CHECK(uploader.surface().config().width == 4u);
  CHECK(uploader.surface().config().height == 2u);
  CHECK(uploader.surface().stats().framesPresented == 1u);
  CHECK(uploader.surface().pendingFlipCount() == 1u);
  CHECK(dev.submitFlipCalls == 1);
  CHECK(dev.lastSubmitArg == 1);
  CHECK(bufferMatchesRgba(uploader.surface().bufferData(0), frame0.data(), 4,
                         2, 4));
  const uint32_t* slot1 =
      static_cast<const uint32_t*>(uploader.surface().bufferData(1));
  const uint32_t* slot2 =
      static_cast<const uint32_t*>(uploader.surface().bufferData(2));
  CHECK(slot1[0] == 0u && slot1[7] == 0u);
  CHECK(slot2[0] == 0u && slot2[7] == 0u);

  // Same geometry -> no reopen; second upload queues flip arg 2 on slot 1.
  const std::vector<uint8_t> frame1 = makeRgba(4, 2, 1);
  const VideoFrameView view1 = makeView(frame1, 4, 2, 1);
  CHECK_MSG(uploader.upload(view1, &error), error);
  CHECK(dev.openCalls == 1);
  CHECK(uploader.stats().surfacesOpened == 1u);
  CHECK(uploader.stats().bufferAllocations == 1u);
  CHECK(uploader.stats().uploads == 2u);
  CHECK(uploader.stats().uploadedFrames == 2u);
  CHECK(uploader.stats().geometryReopens == 0u);
  CHECK(alloc.liveBytes() == 96u);
  CHECK(uploader.surface().pendingFlipCount() == 2u);
  CHECK(dev.submitFlipCalls == 2);
  CHECK(dev.lastSubmitArg == 2);
  CHECK(bufferMatchesRgba(uploader.surface().bufferData(1), frame1.data(), 4,
                         2, 4));

  // Geometry change 4x2 -> 2x2 closes/releases and reopens lazily.
  const std::vector<uint8_t> frame2 = makeRgba(2, 2, 2);
  const VideoFrameView view2 = makeView(frame2, 2, 2, 0);
  CHECK_MSG(uploader.upload(view2, &error), error);
  CHECK(uploader.isOpen());
  CHECK(uploader.surfaceWidth() == 2u);
  CHECK(uploader.surfaceHeight() == 2u);
  CHECK(uploader.stats().geometryReopens == 1u);
  CHECK(uploader.stats().surfacesOpened == 2u);
  CHECK(uploader.stats().surfacesClosed == 1u);
  CHECK(uploader.stats().bufferAllocations == 2u);
  CHECK(uploader.stats().bufferReleases == 1u);
  CHECK(uploader.stats().uploads == 3u);
  CHECK(uploader.stats().uploadedFrames == 3u);
  CHECK(uploader.stats().bytesCleared == 144u);  // 96 + 48
  CHECK(alloc.liveBytes() == 48u);
  CHECK(dev.openCalls == 2);
  CHECK(dev.registerCalls == 2);
  CHECK(dev.closeCalls == 1);
  CHECK(dev.unregisterCalls == 1);
  CHECK(dev.submitFlipCalls == 3);
  CHECK(dev.lastSubmitArg == 1);  // new surface resets flip arg
  CHECK(bufferMatchesRgba(uploader.surface().bufferData(0), frame2.data(), 2,
                         2, 2));

  // openSurface with same geometry is a no-op.
  error.clear();
  CHECK(uploader.openSurface(2, 2, &error));
  CHECK(dev.openCalls == 2);
  CHECK(uploader.stats().surfacesOpened == 2u);
  // Invalid geometry fails without closing the current surface.
  CHECK(!uploader.openSurface(0, 2, &error));
  CHECK(!error.empty());
  CHECK(uploader.isOpen());
  CHECK(uploader.surfaceWidth() == 2u);
  CHECK(alloc.liveBytes() == 48u);

  // Explicit geometry change via openSurface.
  error.clear();
  CHECK_MSG(uploader.openSurface(4, 2, &error), error);
  CHECK(uploader.surfaceWidth() == 4u);
  CHECK(uploader.stats().geometryReopens == 2u);
  CHECK(uploader.stats().surfacesOpened == 3u);
  CHECK(uploader.stats().surfacesClosed == 2u);
  CHECK(uploader.stats().bufferAllocations == 3u);
  CHECK(uploader.stats().bufferReleases == 2u);
  CHECK(alloc.liveBytes() == 96u);
  CHECK(dev.openCalls == 3);
  CHECK(uploader.surface().pendingFlipCount() == 0u);

  // onVideoClosed releases everything and is idempotent.
  uploader.onVideoClosed();
  CHECK(!uploader.isOpen());
  CHECK(!uploader.surface().isOpen());
  CHECK(alloc.liveBytes() == 0u);
  CHECK(uploader.stats().videoCloses == 1u);
  CHECK(uploader.stats().surfacesClosed == 3u);
  CHECK(uploader.stats().bufferReleases == 3u);
  CHECK(dev.closeCalls == 3);
  uploader.onVideoClosed();
  CHECK(uploader.stats().videoCloses == 2u);
  CHECK(uploader.stats().surfacesClosed == 3u);
  CHECK(uploader.stats().bufferReleases == 3u);
  CHECK(dev.closeCalls == 3);

  // Upload after onVideoClosed reopens lazily.
  error.clear();
  CHECK_MSG(uploader.upload(view0, &error), error);
  CHECK(uploader.isOpen());
  CHECK(dev.openCalls == 4);
  CHECK(uploader.stats().surfacesOpened == 4u);
  CHECK(uploader.stats().uploads == 4u);
  CHECK(alloc.liveBytes() == 96u);
  uploader.onVideoClosed();
  CHECK(alloc.liveBytes() == 0u);

  // Destructor releases an open surface and buffers.
  HeapPs4VideoOutBufferAllocator alloc2;
  FakeVideoOutDevice dev2;
  {
    Ps4VideoOutUploader scoped(&dev2, &clock, &alloc2);
    CHECK_MSG(scoped.upload(view0, &error), error);
    CHECK(alloc2.liveBytes() == 96u);
    CHECK(dev2.openCalls == 1);
  }
  CHECK(alloc2.liveBytes() == 0u);
  CHECK(dev2.openCalls == 1);
  CHECK(dev2.closeCalls == 1);
  CHECK(dev2.unregisterCalls == 1);
}

void testPs4VideoOutUploaderFailClosedAndOptions() {
  FakeClock clock;
  FakeVideoOutDevice dev;
  HeapPs4VideoOutBufferAllocator alloc;
  Ps4VideoOutConfig config;
  config.clearBuffersOnOpen = false;
  Ps4VideoOutUploader uploader(&dev, &clock, &alloc, config);
  const std::vector<uint8_t> frame = makeRgba(4, 2, 0);
  const VideoFrameView view = makeView(frame, 4, 2, 0);
  std::string error;

  CHECK_MSG(uploader.upload(view, &error), error);
  CHECK(uploader.stats().bytesCleared == 0u);
  CHECK(alloc.liveBytes() == 96u);
  CHECK(uploader.isOpen());
  CHECK(uploader.stats().uploads == 1u);

  // Device submit failure -> surface fails closed; uploader releases buffers.
  dev.failSubmitFlip = true;
  error.clear();
  CHECK(!uploader.upload(view, &error));
  CHECK(contains(error, "sceVideoOutSubmitFlip failed rc=-13"));
  CHECK(uploader.stats().failedUploads == 1u);
  CHECK(uploader.stats().uploads == 1u);
  CHECK(!uploader.isOpen());
  CHECK(!uploader.surface().isOpen());
  CHECK(uploader.surface().failed());
  CHECK(uploader.surfaceWidth() == 0u);
  CHECK(alloc.liveBytes() == 0u);
  CHECK(uploader.stats().bufferReleases == 1u);
  CHECK(uploader.stats().bufferAllocations == 1u);
  CHECK(uploader.stats().surfacesClosed == 0u);  // already closed by surface
  CHECK(dev.unregisterCalls == 1);
  CHECK(dev.closeCalls == 1);

  // Clearing the fault lets the next upload reopen from scratch.
  dev.failSubmitFlip = false;
  error.clear();
  CHECK_MSG(uploader.upload(view, &error), error);
  CHECK(uploader.isOpen());
  CHECK(dev.openCalls == 2);
  CHECK(uploader.stats().surfacesOpened == 2u);
  CHECK(uploader.stats().uploads == 2u);
  CHECK(uploader.stats().uploadedFrames == 2u);
  CHECK(uploader.stats().failedUploads == 1u);
  CHECK(uploader.stats().bufferReleases == 1u);
  CHECK(alloc.liveBytes() == 96u);
  // Failed submit still reached the device (2), then the reopened upload (3).
  CHECK(dev.submitFlipCalls == 3);
  CHECK(dev.lastSubmitArg == 1);

  // Geometry change whose reopen fails releases the new allocation cleanly.
  dev.openRc = -3;
  const std::vector<uint8_t> frame2 = makeRgba(2, 2, 0);
  const VideoFrameView view2 = makeView(frame2, 2, 2, 0);
  error.clear();
  CHECK(!uploader.upload(view2, &error));
  CHECK(contains(error, "sceVideoOutOpen failed rc=-3"));
  CHECK(uploader.stats().failedUploads == 2u);
  CHECK(uploader.stats().geometryReopens == 1u);
  CHECK(uploader.stats().surfacesClosed == 1u);
  CHECK(!uploader.isOpen());
  CHECK(alloc.liveBytes() == 0u);
  CHECK(dev.openCalls == 3);
  CHECK(dev.closeCalls == 2);
  CHECK(uploader.stats().surfacesOpened == 2u);

  dev.openRc = 0;
  error.clear();
  CHECK_MSG(uploader.upload(view2, &error), error);
  CHECK(uploader.isOpen());
  CHECK(uploader.surfaceWidth() == 2u);
  CHECK(uploader.stats().surfacesOpened == 3u);
  CHECK(alloc.liveBytes() == 48u);

  // Default null allocator uses the internal heap fallback.
  FakeClock clock3;
  FakeVideoOutDevice dev3;
  {
    Ps4VideoOutUploader fallback(&dev3, &clock3, nullptr);
    CHECK_MSG(fallback.upload(view, &error), error);
    CHECK(fallback.isOpen());
    CHECK(dev3.openCalls == 1);
  }
  CHECK(dev3.closeCalls == 1);

  // Custom allocator failure modes never touch the device.
  FakeClock clock4;
  FakeVideoOutDevice dev4;
  {
    FakeAllocator fake;
    fake.mode = FakeAllocator::Mode::FailAllocate;
    Ps4VideoOutUploader u(&dev4, &clock4, &fake, Ps4VideoOutConfig{});
    error.clear();
    CHECK(!u.openSurface(4, 2, &error));
    CHECK(contains(error, "fake allocation failure"));
    CHECK(fake.allocateCalls == 1);
    CHECK(fake.releaseCalls == 0);
    CHECK(dev4.openCalls == 0);

    fake.mode = FakeAllocator::Mode::WrongCount;
    error.clear();
    CHECK(!u.openSurface(4, 2, &error));
    CHECK(contains(error, "wrong buffer count"));
    CHECK(fake.allocateCalls == 2);
    CHECK(fake.releaseCalls == 1);
    CHECK(dev4.openCalls == 0);

    fake.mode = FakeAllocator::Mode::NullBuffer;
    error.clear();
    CHECK(!u.openSurface(4, 2, &error));
    CHECK(contains(error, "null buffer"));
    CHECK(fake.allocateCalls == 3);
    CHECK(fake.releaseCalls == 2);
    CHECK(dev4.openCalls == 0);

    // Successful open, then device open failure releases via the allocator.
    fake.mode = FakeAllocator::Mode::Good;
    error.clear();
    CHECK_MSG(u.openSurface(4, 2, &error), error);
    CHECK(fake.allocateCalls == 4);
    CHECK(dev4.openCalls == 1);
    CHECK(fake.blocks.size() == 3u);
    u.onVideoClosed();
    CHECK(fake.releaseCalls == 3);
    CHECK(fake.blocks.empty());

    dev4.openRc = -8;
    error.clear();
    CHECK(!u.openSurface(4, 2, &error));
    CHECK(contains(error, "sceVideoOutOpen failed rc=-8"));
    CHECK(fake.allocateCalls == 5);
    CHECK(fake.releaseCalls == 4);
    CHECK(fake.blocks.empty());
    dev4.openRc = 0;
  }
}
