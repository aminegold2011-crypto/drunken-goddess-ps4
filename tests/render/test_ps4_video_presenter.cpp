// Host tests for the unified PS4 video presenter (task s10).
//
// Ps4VideoPresenter is driven through the deterministic host Software renderer
// (renderer.h + software_backend.cpp). The tests cover:
//   * configureVideo validation + timeline reset;
//   * RGBA8 (strided) / YUV420p / NV12 uploads into a Renderer texture, with
//     BT.709 limited and explicit YUV conversion options;
//   * aspect-fit presentation, pixel output (movie, letterbox, clear color,
//     opacity tint, overlay) and captureFrame probes;
//   * overlay callback context/counters, overlay rejection and renderer
//     rejected-command detection;
//   * explicit-time pacing with loop unwrapping, backward jumps, seeks,
//     timeline resets, ended hold, dropped frames and pacing mismatches;
//   * audio master clock priority (loops, backward jumps, fallback, ended
//     bypass) and wall-clock fallback (pause, rate, loop wrap, bad inputs);
//   * drawMovie=false / opacity 0 skip behavior;
//   * onVideoClosed, destructor cleanup, uninitialized renderer failures and
//     the deterministic makeReport() text (including single VideoOut owner).
//
// The real PS4 GNM device/VideoOut path is compiled and run in PS4 CI
// (dg_ps4_video_smoke); the presenter itself never opens VideoOut.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <iostream>
#include <limits>
#include <string>
#include <vector>

#include "render/backend.h"
#include "render/ps4/ps4_video_presenter.h"
#include "render/renderer.h"
#include "video/video_convert.h"

namespace {

using namespace dg::render;
using namespace dg::render::ps4;
using dg::video::PixelFormat;
using dg::video::VideoFrameView;
using dg::video::VideoInfo;
using dg::video::YuvConversionOptions;
using dg::video::YuvMatrix;
using dg::video::YuvRange;

int g_checks = 0;
int g_failures = 0;

#define CHECK(expr)                                                                         \
  do {                                                                                      \
    ++g_checks;                                                                             \
    if (!(expr)) {                                                                          \
      ++g_failures;                                                                         \
      std::cerr << "FAIL " << __FILE__ << ":" << __LINE__ << ": " << #expr << "\n";        \
    }                                                                                       \
  } while (0)

#define CHECK_EQ(actual, expected)                                                          \
  do {                                                                                      \
    ++g_checks;                                                                             \
    const auto a_ = static_cast<long long>(actual);                                         \
    const auto e_ = static_cast<long long>(expected);                                       \
    if (!(a_ == e_)) {                                                                      \
      ++g_failures;                                                                         \
      std::cerr << "FAIL " << __FILE__ << ":" << __LINE__ << ": " << #actual << " == "      \
                << #expected << " (got " << a_ << ", expected " << e_ << ")\n";            \
    }                                                                                       \
  } while (0)

bool nearf(float a, float b, float eps = 1e-4f) {
  return std::fabs(a - b) <= eps;
}

bool neard(double a, double b, double eps = 1e-6) {
  return std::isfinite(a) && std::fabs(a - b) <= eps;
}

bool colorNear(const Color& a, const Color& b, int tolerance = 1) {
  const auto close = [tolerance](std::uint8_t x, std::uint8_t y) {
    const int diff = static_cast<int>(x) - static_cast<int>(y);
    return diff >= -tolerance && diff <= tolerance;
  };
  return close(a.r, b.r) && close(a.g, b.g) && close(a.b, b.b) &&
         close(a.a, b.a);
}

bool contains(const std::string& haystack, const std::string& needle) {
  return haystack.find(needle) != std::string::npos;
}

bool initSoftware(Renderer& renderer, std::uint32_t width = 64,
                  std::uint32_t height = 36) {
  RendererConfig config;
  config.backend = BackendKind::Software;
  config.width = width;
  config.height = height;
  std::string error;
  const bool ok = renderer.initialize(config, &error);
  if (!ok) {
    std::cerr << "software renderer init failed: " << error << "\n";
  }
  return ok;
}

Color pixelAt(const std::vector<std::uint8_t>& fb, std::uint32_t width,
              std::uint32_t x, std::uint32_t y) {
  const std::size_t i = (static_cast<std::size_t>(y) * width + x) * 4u;
  if (i + 3 >= fb.size()) {
    return Color(1, 2, 3, 4);  // sentinel
  }
  return Color(fb[i + 0], fb[i + 1], fb[i + 2], fb[i + 3]);
}

bool capture(Renderer& renderer, std::vector<std::uint8_t>& out) {
  out.clear();
  std::string error;
  const bool ok = renderer.captureFrame(out, &error);
  if (!ok) {
    std::cerr << "captureFrame failed: " << error << "\n";
  }
  return ok;
}

struct OwnedFrame {
  std::uint32_t width = 0;
  std::uint32_t height = 0;
  PixelFormat format = PixelFormat::Rgba8;
  std::vector<std::uint8_t> p0;
  std::vector<std::uint8_t> p1;
  std::vector<std::uint8_t> p2;
  std::uint32_t stride0 = 0;
  std::uint32_t stride1 = 0;
  std::uint32_t stride2 = 0;
  std::uint32_t frameIndex = 0;
  double mediaTime = 0.0;

  VideoFrameView view() const {
    VideoFrameView v;
    v.width = width;
    v.height = height;
    v.format = format;
    v.data = p0.data();
    v.stride = stride0;
    v.sizeBytes = p0.size();
    v.frameIndex = frameIndex;
    v.mediaTimeSeconds = mediaTime;
    v.frameTimestampSeconds = mediaTime;
    if (format == PixelFormat::Yuv420p) {
      v.data2 = p1.data();
      v.stride2 = stride1;
      v.sizeBytes2 = p1.size();
      v.data3 = p2.data();
      v.stride3 = stride2;
      v.sizeBytes3 = p2.size();
    } else if (format == PixelFormat::Nv12) {
      v.data2 = p1.data();
      v.stride2 = stride1;
      v.sizeBytes2 = p1.size();
    }
    return v;
  }
};

void putRgba(std::vector<std::uint8_t>& buffer, std::size_t offset,
             const Color& c) {
  buffer[offset + 0] = c.r;
  buffer[offset + 1] = c.g;
  buffer[offset + 2] = c.b;
  buffer[offset + 3] = c.a;
}

OwnedFrame makeSolidRgba(std::uint32_t width, std::uint32_t height,
                         const Color& c, std::uint32_t frameIndex = 0,
                         double mediaTime = 0.0, std::uint32_t padding = 0) {
  OwnedFrame f;
  f.width = width;
  f.height = height;
  f.format = PixelFormat::Rgba8;
  f.stride0 = width * 4u + padding;
  f.p0.assign(static_cast<std::size_t>(f.stride0) * height, 0xEE);
  for (std::uint32_t y = 0; y < height; ++y) {
    for (std::uint32_t x = 0; x < width; ++x) {
      putRgba(f.p0, static_cast<std::size_t>(y) * f.stride0 + x * 4u, c);
    }
  }
  f.frameIndex = frameIndex;
  f.mediaTime = mediaTime;
  return f;
}

// 2x2 RGBA frame with distinct quadrants and row padding.
OwnedFrame makeQuadrantRgba(std::uint32_t frameIndex = 5,
                            double mediaTime = 0.25) {
  OwnedFrame f;
  f.width = 2;
  f.height = 2;
  f.format = PixelFormat::Rgba8;
  f.stride0 = 12;  // 8 bytes payload + 4 bytes padding per row
  f.p0.assign(static_cast<std::size_t>(f.stride0) * 2, 0xEE);
  putRgba(f.p0, 0 * f.stride0 + 0, Color(255, 0, 0, 255));    // top-left red
  putRgba(f.p0, 0 * f.stride0 + 4, Color(0, 255, 0, 255));    // top-right green
  putRgba(f.p0, 1 * f.stride0 + 0, Color(0, 0, 255, 255));    // bottom-left blue
  putRgba(f.p0, 1 * f.stride0 + 4, Color(255, 255, 255, 255));  // bottom-right
  f.frameIndex = frameIndex;
  f.mediaTime = mediaTime;
  return f;
}

OwnedFrame makeYuv420Solid(std::uint32_t width, std::uint32_t height,
                           std::uint8_t y, std::uint8_t u, std::uint8_t v,
                           std::uint32_t frameIndex = 0,
                           double mediaTime = 0.0) {
  OwnedFrame f;
  f.width = width;
  f.height = height;
  f.format = PixelFormat::Yuv420p;
  f.stride0 = width;
  f.stride1 = width / 2u;
  f.stride2 = width / 2u;
  f.p0.assign(static_cast<std::size_t>(width) * height, y);
  f.p1.assign(static_cast<std::size_t>(f.stride1) * (height / 2u), u);
  f.p2.assign(static_cast<std::size_t>(f.stride2) * (height / 2u), v);
  f.frameIndex = frameIndex;
  f.mediaTime = mediaTime;
  return f;
}

// 4x4 YUV420p with the top half white (Y=235) and bottom half black (Y=16).
OwnedFrame makeYuv420Split(std::uint32_t frameIndex = 0,
                           double mediaTime = 0.0) {
  OwnedFrame f = makeYuv420Solid(4, 4, 128, 128, 128, frameIndex, mediaTime);
  for (std::uint32_t y = 0; y < 4; ++y) {
    const std::uint8_t luma = y < 2 ? 235 : 16;
    for (std::uint32_t x = 0; x < 4; ++x) {
      f.p0[static_cast<std::size_t>(y) * 4 + x] = luma;
    }
  }
  return f;
}

// 4x4 NV12 with the top half white and bottom half black.
OwnedFrame makeNv12Split(std::uint32_t frameIndex = 0,
                         double mediaTime = 0.0) {
  OwnedFrame f;
  f.width = 4;
  f.height = 4;
  f.format = PixelFormat::Nv12;
  f.stride0 = 4;
  f.stride1 = 4;
  f.p0.assign(16, 128);
  for (std::uint32_t y = 0; y < 4; ++y) {
    const std::uint8_t luma = y < 2 ? 235 : 16;
    for (std::uint32_t x = 0; x < 4; ++x) {
      f.p0[static_cast<std::size_t>(y) * 4 + x] = luma;
    }
  }
  f.p1.assign(8, 128);  // 2 chroma rows * 4 bytes interleaved U,V = 128
  f.frameIndex = frameIndex;
  f.mediaTime = mediaTime;
  return f;
}

VideoInfo makeInfo(std::uint32_t width, std::uint32_t height, double fps,
                   std::uint32_t frameCount, PixelFormat format) {
  VideoInfo info;
  info.width = width;
  info.height = height;
  info.fps = fps;
  info.frameCount = frameCount;
  info.format = format;
  return info;
}

// ---------------------------------------------------------------------------
// fitRect
// ---------------------------------------------------------------------------
void test_fit_rect() {
  std::cout << "[test] Ps4VideoPresenter::fitRect\n";

  Rect r = Ps4VideoPresenter::fitRect(320, 180, 1920, 1080);
  CHECK(nearf(r.x, 0.0f));
  CHECK(nearf(r.y, 0.0f));
  CHECK(nearf(r.width, 1920.0f));
  CHECK(nearf(r.height, 1080.0f));

  // Letterbox: 16:9 into square surface.
  r = Ps4VideoPresenter::fitRect(320, 180, 1000, 1000);
  CHECK(nearf(r.x, 0.0f));
  CHECK(nearf(r.y, 218.75f));
  CHECK(nearf(r.width, 1000.0f));
  CHECK(nearf(r.height, 562.5f));

  // Pillarbox: portrait 180x320 into 640x480.
  r = Ps4VideoPresenter::fitRect(180, 320, 640, 480);
  CHECK(nearf(r.x, 185.0f));
  CHECK(nearf(r.y, 0.0f));
  CHECK(nearf(r.width, 270.0f));
  CHECK(nearf(r.height, 480.0f));

  // Small 4x2 movie into 64x36 surface: integer scale 16 -> 64x32 at y=2.
  r = Ps4VideoPresenter::fitRect(4, 2, 64, 36);
  CHECK(nearf(r.x, 0.0f));
  CHECK(nearf(r.y, 2.0f));
  CHECK(nearf(r.width, 64.0f));
  CHECK(nearf(r.height, 32.0f));

  // Zero dimensions produce a zero rectangle.
  r = Ps4VideoPresenter::fitRect(0, 180, 1920, 1080);
  CHECK(nearf(r.x, 0.0f) && nearf(r.y, 0.0f) && nearf(r.width, 0.0f) &&
        nearf(r.height, 0.0f));
  r = Ps4VideoPresenter::fitRect(320, 180, 0, 1080);
  CHECK(nearf(r.width, 0.0f) && nearf(r.height, 0.0f));
  r = Ps4VideoPresenter::fitRect(320, 0, 1920, 1080);
  CHECK(nearf(r.width, 0.0f));
  r = Ps4VideoPresenter::fitRect(320, 180, 1920, 0);
  CHECK(nearf(r.height, 0.0f));
}

// ---------------------------------------------------------------------------
// configureVideo validation + timeline reset
// ---------------------------------------------------------------------------
void test_config_validation() {
  std::cout << "[test] Ps4VideoPresenter configureVideo validation\n";

  Renderer renderer;
  CHECK(initSoftware(renderer, 64, 36));
  Ps4VideoPresenter presenter(renderer);

  CHECK(!presenter.isConfigured());
  CHECK(!presenter.hasFrame());
  CHECK(presenter.textureId() == kInvalidTexture);
  CHECK_EQ(presenter.textureWidth(), 0);
  CHECK_EQ(presenter.textureHeight(), 0);
  CHECK_EQ(presenter.stats().configureCalls, 0);
  CHECK_EQ(presenter.lastContext().surfaceWidth, 0);
  CHECK(!presenter.lastContext().hasVideo);
  CHECK(presenter.lastContext().frameIndex == kNoVideoFrame);

  std::string error;
  CHECK(!presenter.configureVideo(VideoInfo{}, &error));
  CHECK(contains(error, "invalid video info"));
  CHECK(!presenter.isConfigured());

  error.clear();
  CHECK(!presenter.configureVideo(makeInfo(0, 8, 24.0, 48, PixelFormat::Rgba8),
                                  &error));
  CHECK(contains(error, "invalid video info"));
  error.clear();
  CHECK(!presenter.configureVideo(makeInfo(8, 0, 24.0, 48, PixelFormat::Rgba8),
                                  &error));
  CHECK(!presenter.configureVideo(makeInfo(8, 8, 0.0, 48, PixelFormat::Rgba8)));
  CHECK(!presenter.configureVideo(
      makeInfo(8, 8, std::numeric_limits<double>::quiet_NaN(), 48,
               PixelFormat::Rgba8)));
  CHECK(!presenter.configureVideo(
      makeInfo(8, 8, 24.0, 0, PixelFormat::Rgba8)));
  // 4:2:0 requires even dimensions (VideoInfo::valid()).
  error.clear();
  CHECK(!presenter.configureVideo(makeInfo(3, 2, 24.0, 10, PixelFormat::Yuv420p),
                                  &error));
  CHECK(contains(error, "invalid video info"));
  // Exceeds kMaxTextureDimension.
  error.clear();
  CHECK(!presenter.configureVideo(
      makeInfo(kMaxTextureDimension + 1, 8, 24.0, 10, PixelFormat::Rgba8),
      &error));
  CHECK(contains(error, "exceed max texture dimension"));
  CHECK_EQ(presenter.stats().configureCalls, 0);
  CHECK(!presenter.isConfigured());

  const VideoInfo info =
      makeInfo(320, 180, 24.0, 48, PixelFormat::Yuv420p);
  error.clear();
  CHECK(presenter.configureVideo(info, &error));
  CHECK(error.empty());
  CHECK(presenter.isConfigured());
  CHECK_EQ(presenter.stats().configureCalls, 1);
  CHECK_EQ(presenter.videoInfo().width, 320);
  CHECK_EQ(presenter.videoInfo().height, 180);
  CHECK(presenter.videoInfo().fps == 24.0);
  CHECK_EQ(presenter.videoInfo().frameCount, 48);
  CHECK(presenter.videoInfo().format == PixelFormat::Yuv420p);
  CHECK(presenter.pacer().configured());
  CHECK(presenter.pacer().config().fps == 24.0);
  CHECK_EQ(presenter.pacer().config().frameCount, 48);
  CHECK(neard(presenter.pacer().durationSeconds(), 2.0));

  // Present with explicit time moves the timeline, then configureVideo resets
  // it (and keeps cumulative stats).
  Ps4VideoPresenterRequest req;
  req.hasMediaTime = true;
  req.mediaTimeSeconds = 1.0;
  req.playing = true;
  req.opacity = 1.0;
  CHECK(presenter.present(req));
  CHECK(neard(presenter.masterTimeSeconds(), 1.0));
  CHECK(neard(presenter.localTimeSeconds(), 1.0));
  CHECK(!presenter.hasFrame());

  CHECK(presenter.configureVideo(info, &error));
  CHECK_EQ(presenter.stats().configureCalls, 2);
  CHECK(neard(presenter.masterTimeSeconds(), 0.0));
  CHECK(neard(presenter.localTimeSeconds(), 0.0));
  CHECK_EQ(presenter.lap(), 0);
  CHECK(!presenter.lastStep().newFrame);
  CHECK(!presenter.lastStep().repeated);
  CHECK(!presenter.lastStep().ended);
  // configureVideo does not destroy an already-uploaded texture.
  CHECK(!presenter.hasFrame());

  // Invalid reconfigure keeps the previous configuration.
  error.clear();
  CHECK(!presenter.configureVideo(makeInfo(8, 8, -1.0, 8, PixelFormat::Rgba8),
                                  &error));
  CHECK(!error.empty());
  CHECK(presenter.isConfigured());
  CHECK_EQ(presenter.videoInfo().width, 320);
  CHECK_EQ(presenter.stats().configureCalls, 2);

  renderer.shutdown();
}

// ---------------------------------------------------------------------------
// Uploads (RGBA8 strided / YUV420p / NV12), rendering, conversion probes
// ---------------------------------------------------------------------------
void test_upload_and_render() {
  std::cout << "[test] Ps4VideoPresenter uploads + aspect-fit render\n";

  Renderer renderer;
  CHECK(initSoftware(renderer, 64, 36));

  Ps4VideoPresenterConfig config;
  config.movieFilter = FilterMode::Nearest;
  config.clearColor = Color::black();
  Ps4VideoPresenter presenter(renderer, config);

  // Unconfigured present: no timeline, pacer unconfigured.
  std::vector<std::uint8_t> fb;
  CHECK(capture(renderer, fb));

  // Invalid uploads.
  std::string error;
  VideoFrameView empty;
  CHECK(!presenter.upload(empty, &error));
  CHECK(contains(error, "frame dimensions must be positive"));
  CHECK_EQ(presenter.stats().uploadFailures, 1);
  CHECK_EQ(presenter.stats().uploads, 0);
  CHECK(!presenter.hasFrame());
  CHECK(presenter.textureId() == kInvalidTexture);

  // Strided RGBA 2x2 quadrants.
  OwnedFrame quad = makeQuadrantRgba(5, 0.25);
  error.clear();
  CHECK(presenter.upload(quad.view(), &error));
  CHECK(error.empty());
  CHECK(presenter.hasFrame());
  CHECK(presenter.textureId() != kInvalidTexture);
  CHECK_EQ(presenter.textureWidth(), 2);
  CHECK_EQ(presenter.textureHeight(), 2);
  CHECK_EQ(presenter.lastUploadedFrameIndex(), 5);
  CHECK(neard(presenter.lastUploadedMediaTimeSeconds(), 0.25));
  CHECK_EQ(presenter.stats().uploads, 1);
  CHECK_EQ(presenter.stats().rgbaUploads, 1);
  CHECK_EQ(presenter.stats().yuvUploads, 0);
  CHECK_EQ(presenter.stats().textureCreates, 1);
  CHECK_EQ(presenter.stats().textureUpdates, 0);
  CHECK_EQ(presenter.stats().textureDestroys, 0);
  CHECK_EQ(renderer.stats().live_textures, 1);
  const TextureId firstTexture = presenter.textureId();

  // Present unconfigured: movie drawn aspect-fit (36x36 at x=14, y=0) with
  // nearest sampling; letterbox bars show the clear color.
  Ps4VideoPresenterRequest req;
  req.hasMediaTime = true;
  req.mediaTimeSeconds = 0.0;
  req.playing = true;
  req.opacity = 1.0;
  error.clear();
  CHECK(presenter.present(req, {}, &error));
  CHECK(error.empty());
  const Ps4VideoPresentContext& ctx = presenter.lastContext();
  CHECK(ctx.configured == false);
  CHECK(ctx.hasVideo);
  CHECK(ctx.frameIndex == 5);
  CHECK(ctx.pacerFrameIndex == kNoVideoFrame);
  CHECK(ctx.movieVisible);
  CHECK(ctx.movieRect.x == 14.0f || nearf(ctx.movieRect.x, 14.0f));
  CHECK(nearf(ctx.movieRect.y, 0.0f));
  CHECK(nearf(ctx.movieRect.width, 36.0f));
  CHECK(nearf(ctx.movieRect.height, 36.0f));
  CHECK_EQ(ctx.surfaceWidth, 64);
  CHECK_EQ(ctx.surfaceHeight, 36);
  CHECK(ctx.opacity == 1.0);
  CHECK(ctx.playing);
  CHECK(!ctx.paused);
  CHECK(!ctx.ended);
  CHECK_EQ(presenter.stats().presents, 1);
  CHECK_EQ(presenter.stats().presentFailures, 0);
  CHECK_EQ(presenter.stats().movieDraws, 1);
  CHECK_EQ(presenter.stats().movieSkips, 0);
  CHECK_EQ(presenter.stats().explicitTimeTicks, 0);
  CHECK_EQ(presenter.stats().audioClockTicks, 0);
  CHECK_EQ(presenter.stats().wallTimeTicks, 0);
  CHECK_EQ(renderer.stats().frame_index, 1);
  CHECK_EQ(renderer.stats().draw_calls, 1);
  CHECK_EQ(renderer.stats().rejected_commands, 0);
  CHECK(!renderer.inFrame());
  CHECK_EQ(renderer.stats().live_pipelines, 1);

  CHECK(capture(renderer, fb));
  CHECK(fb.size() == 64u * 36u * 4u);
  // Movie texture quadrants (pixel centers): left x=23, right x=41; top y=9,
  // bottom y=27. Rect starts at x=14.
  CHECK(colorNear(pixelAt(fb, 64, 23, 9), Color(255, 0, 0, 255), 0));
  CHECK(colorNear(pixelAt(fb, 64, 41, 9), Color(0, 255, 0, 255), 0));
  CHECK(colorNear(pixelAt(fb, 64, 23, 27), Color(0, 0, 255, 255), 0));
  CHECK(colorNear(pixelAt(fb, 64, 41, 27), Color(255, 255, 255, 255), 0));
  // Pillarbox bars (outside the 36x36 movie rect: x < 14 and x >= 50).
  CHECK(colorNear(pixelAt(fb, 64, 2, 18), Color(0, 0, 0, 255), 0));
  CHECK(colorNear(pixelAt(fb, 64, 61, 18), Color(0, 0, 0, 255), 0));

  // Same-size RGBA upload updates the existing texture.
  OwnedFrame solid = makeSolidRgba(2, 2, Color(200, 100, 50, 255), 6, 0.5);
  error.clear();
  CHECK(presenter.upload(solid.view(), &error));
  CHECK_EQ(presenter.stats().uploads, 2);
  CHECK_EQ(presenter.stats().rgbaUploads, 2);
  CHECK_EQ(presenter.stats().textureCreates, 1);
  CHECK_EQ(presenter.stats().textureUpdates, 1);
  CHECK_EQ(presenter.textureId(), firstTexture);
  CHECK_EQ(presenter.lastUploadedFrameIndex(), 6);
  CHECK(neard(presenter.lastUploadedMediaTimeSeconds(), 0.5));

  req.opacity = 0.5;
  CHECK(presenter.present(req));
  CHECK_EQ(presenter.stats().movieDraws, 2);
  CHECK_EQ(presenter.stats().presents, 2);
  CHECK(capture(renderer, fb));
  // Alpha 128 tint over opaque black clear.
  CHECK(colorNear(pixelAt(fb, 64, 32, 18), Color(100, 50, 25, 255), 1));

  // YUV420p 4x4 (different dims -> destroy old texture + create new one).
  OwnedFrame yuv = makeYuv420Split(2, 0.2);
  error.clear();
  CHECK(presenter.upload(yuv.view(), &error));
  CHECK_EQ(presenter.stats().uploads, 3);
  CHECK_EQ(presenter.stats().rgbaUploads, 2);
  CHECK_EQ(presenter.stats().yuvUploads, 1);
  CHECK_EQ(presenter.stats().textureCreates, 2);
  CHECK_EQ(presenter.stats().textureUpdates, 1);
  CHECK_EQ(presenter.stats().textureDestroys, 1);
  CHECK(presenter.textureId() != firstTexture);
  CHECK_EQ(presenter.textureWidth(), 4);
  CHECK_EQ(presenter.textureHeight(), 4);
  CHECK(neard(presenter.lastUploadedMediaTimeSeconds(), 0.2));

  req.opacity = 1.0;
  CHECK(presenter.present(req));
  CHECK(capture(renderer, fb));
  // fitRect(4,4,64,36) = 36x36 at x=14,y=0; top half white, bottom half black.
  CHECK(colorNear(pixelAt(fb, 64, 32, 5), Color(255, 255, 255, 255), 0));
  CHECK(colorNear(pixelAt(fb, 64, 32, 30), Color(0, 0, 0, 255), 0));
  CHECK(colorNear(pixelAt(fb, 64, 5, 18), Color(0, 0, 0, 255), 0));
  CHECK_EQ(presenter.stats().yuvUploads, 1);
  const TextureId yuvTexture = presenter.textureId();

  // NV12 same dims -> update in place.
  OwnedFrame nv12 = makeNv12Split(3, 0.3);
  error.clear();
  CHECK(presenter.upload(nv12.view(), &error));
  CHECK_EQ(presenter.stats().uploads, 4);
  CHECK_EQ(presenter.stats().yuvUploads, 2);
  CHECK_EQ(presenter.stats().textureCreates, 2);
  CHECK_EQ(presenter.stats().textureUpdates, 2);
  CHECK_EQ(presenter.textureId(), yuvTexture);
  CHECK(presenter.present(req));
  CHECK(capture(renderer, fb));
  CHECK(colorNear(pixelAt(fb, 64, 32, 5), Color(255, 255, 255, 255), 0));
  CHECK(colorNear(pixelAt(fb, 64, 32, 30), Color(0, 0, 0, 255), 0));

  // RGBA dimension change 8x4 -> destroy/create again.
  OwnedFrame wide = makeSolidRgba(8, 4, Color(40, 80, 120, 255), 4, 0.4);
  CHECK(presenter.upload(wide.view()));
  CHECK_EQ(presenter.stats().uploads, 5);
  CHECK_EQ(presenter.stats().rgbaUploads, 3);
  CHECK_EQ(presenter.stats().textureCreates, 3);
  CHECK_EQ(presenter.stats().textureUpdates, 2);
  CHECK_EQ(presenter.stats().textureDestroys, 2);
  CHECK_EQ(presenter.textureWidth(), 8);
  CHECK_EQ(presenter.textureHeight(), 4);
  CHECK_EQ(renderer.stats().live_textures, 1);
  const TextureId wideTexture = presenter.textureId();

  // Failed conversions keep the existing texture and bump uploadFailures.
  OwnedFrame oddYuv = makeYuv420Solid(3, 3, 100, 128, 128);
  error.clear();
  CHECK(!presenter.upload(oddYuv.view(), &error));
  CHECK(!error.empty());
  CHECK_EQ(presenter.stats().uploadFailures, 2);
  CHECK_EQ(presenter.stats().uploads, 5);
  CHECK_EQ(presenter.textureId(), wideTexture);
  CHECK_EQ(presenter.textureWidth(), 8);

  OwnedFrame missingChroma = makeYuv420Solid(4, 4, 100, 128, 128);
  missingChroma.p1.clear();
  missingChroma.p2.clear();
  error.clear();
  CHECK(!presenter.upload(missingChroma.view(), &error));
  CHECK(!error.empty());
  CHECK_EQ(presenter.stats().uploadFailures, 3);
  CHECK_EQ(presenter.stats().uploads, 5);

  OwnedFrame badStride = makeSolidRgba(4, 2, Color::white());
  badStride.stride0 = 8;  // < width * 4
  error.clear();
  CHECK(!presenter.upload(badStride.view(), &error));
  CHECK(contains(error, "stride"));
  CHECK_EQ(presenter.stats().uploadFailures, 4);

  OwnedFrame tooWide;
  tooWide.width = kMaxTextureDimension + 1;
  tooWide.height = 2;
  tooWide.format = PixelFormat::Rgba8;
  tooWide.stride0 = tooWide.width * 4u;
  tooWide.p0.assign(static_cast<std::size_t>(tooWide.stride0) * 2, 0);
  error.clear();
  CHECK(!presenter.upload(tooWide.view(), &error));
  CHECK(contains(error, "exceed max texture dimension"));
  CHECK_EQ(presenter.stats().uploadFailures, 5);
  CHECK_EQ(presenter.stats().uploads, 5);
  CHECK_EQ(presenter.textureId(), wideTexture);
  CHECK(!presenter.lastError().empty());

  renderer.shutdown();
}

// ---------------------------------------------------------------------------
// YUV conversion options pass-through (BT.709 limited vs BT.601 full)
// ---------------------------------------------------------------------------
void test_yuv_options_passthrough() {
  std::cout << "[test] Ps4VideoPresenter YUV conversion options\n";

  // 4x4 YUV420p with non-gray chroma so BT.709 vs BT.601 differ clearly.
  OwnedFrame frame = makeYuv420Solid(4, 4, 110, 70, 190, 1, 0.0);

  const auto renderWithOptions = [&](const YuvConversionOptions& options,
                                     Color* sampled) -> bool {
    Renderer renderer;
    if (!initSoftware(renderer, 4, 4)) {
      return false;
    }
    Ps4VideoPresenterConfig config;
    config.yuv = options;
    Ps4VideoPresenter presenter(renderer, config);
    if (!presenter.upload(frame.view())) {
      return false;
    }
    Ps4VideoPresenterRequest req;
    req.hasMediaTime = true;
    req.mediaTimeSeconds = 0.0;
    req.opacity = 1.0;
    if (!presenter.present(req)) {
      return false;
    }
    std::vector<std::uint8_t> fb;
    if (!capture(renderer, fb)) {
      return false;
    }
    *sampled = pixelAt(fb, 4, 2, 2);
    renderer.shutdown();
    return true;
  };

  std::vector<std::uint8_t> expected709;
  YuvConversionOptions opt709;
  opt709.matrix = YuvMatrix::Bt709;
  opt709.range = YuvRange::Limited;
  CHECK(dg::video::videoFrameToRgba8(frame.view(), &expected709, nullptr, opt709));
  std::vector<std::uint8_t> expected601;
  YuvConversionOptions opt601;
  opt601.matrix = YuvMatrix::Bt601;
  opt601.range = YuvRange::Full;
  CHECK(dg::video::videoFrameToRgba8(frame.view(), &expected601, nullptr, opt601));
  // The two matrices/ranges must differ for this color, otherwise the check
  // below would not prove pass-through.
  CHECK(expected709 != expected601);

  Color sampled709;
  Color sampled601;
  CHECK(renderWithOptions(opt709, &sampled709));
  CHECK(renderWithOptions(opt601, &sampled601));
  CHECK(colorNear(sampled709,
                  Color(expected709[0], expected709[1], expected709[2], 255), 0));
  CHECK(colorNear(sampled601,
                  Color(expected601[0], expected601[1], expected601[2], 255), 0));
  CHECK(!colorNear(sampled709, sampled601, 2));
}

// ---------------------------------------------------------------------------
// Overlay callback, counters, rejection paths
// ---------------------------------------------------------------------------
void test_overlay() {
  std::cout << "[test] Ps4VideoPresenter overlay callback\n";

  Renderer renderer;
  CHECK(initSoftware(renderer, 64, 36));
  Ps4VideoPresenterConfig config;
  config.movieFilter = FilterMode::Nearest;
  Ps4VideoPresenter presenter(renderer, config);

  std::string error;
  CHECK(presenter.configureVideo(
      makeInfo(4, 2, 24.0, 48, PixelFormat::Rgba8), &error));
  OwnedFrame movie = makeSolidRgba(4, 2, Color(10, 20, 30, 255), 0, 0.0);
  CHECK(presenter.upload(movie.view(), &error));

  PipelineDesc overlayDesc;
  overlayDesc.blend = BlendMode::None;
  overlayDesc.filter = FilterMode::Nearest;
  overlayDesc.wrap = WrapMode::Clamp;
  const PipelineId overlayPipeline = renderer.createPipeline(overlayDesc, &error);
  CHECK(overlayPipeline != kInvalidPipeline);

  Ps4VideoPresentContext seen;
  int callbackCount = 0;
  const Ps4VideoOverlayCallback goodOverlay =
      [&](Renderer& r, const Ps4VideoPresentContext& context,
          std::string* err) -> bool {
    ++callbackCount;
    seen = context;
    Rect red;
    red.x = 0.0f;
    red.y = 0.0f;
    red.width = 10.0f;
    red.height = 8.0f;
    if (!r.drawRect(overlayPipeline, kInvalidTexture, red,
                    Color(255, 0, 0, 255), UvRect::full(), err)) {
      return false;
    }
    Rect blue;
    blue.x = 10.0f;
    blue.y = 0.0f;
    blue.width = 10.0f;
    blue.height = 8.0f;
    return r.drawRect(overlayPipeline, kInvalidTexture, blue,
                      Color(0, 0, 255, 255), UvRect::full(), err);
  };

  Ps4VideoPresenterRequest req;
  req.hasMediaTime = true;
  req.mediaTimeSeconds = 0.0;
  req.playing = true;
  req.opacity = 1.0;
  error.clear();
  CHECK(presenter.present(req, goodOverlay, &error));
  CHECK(error.empty());
  CHECK_EQ(callbackCount, 1);
  CHECK_EQ(presenter.stats().overlayCalls, 1);
  CHECK_EQ(presenter.stats().overlayDrawCalls, 2);
  CHECK_EQ(presenter.stats().overlayRejects, 0);
  CHECK_EQ(presenter.stats().movieDraws, 1);
  CHECK_EQ(presenter.stats().presents, 1);
  CHECK_EQ(renderer.stats().draw_calls, 3);
  CHECK_EQ(renderer.stats().rejected_commands, 0);

  // Callback saw the full presentation context.
  CHECK_EQ(seen.surfaceWidth, 64);
  CHECK_EQ(seen.surfaceHeight, 36);
  CHECK(seen.hasVideo);
  CHECK(seen.configured);
  CHECK_EQ(seen.frameIndex, 0);
  CHECK_EQ(seen.pacerFrameIndex, 0);
  CHECK(neard(seen.mediaTimeSeconds, 0.0));
  CHECK(neard(seen.masterTimeSeconds, 0.0));
  CHECK_EQ(seen.lap, 0);
  CHECK(neard(seen.durationSeconds, 2.0));
  CHECK(seen.opacity == 1.0);
  CHECK(seen.playing);
  CHECK(!seen.ended);
  CHECK(!seen.paused);
  CHECK(seen.newFrame);
  CHECK(!seen.repeated);
  CHECK(seen.pacerConfigured);
  CHECK_EQ(seen.droppedFrames, 0);
  CHECK(seen.movieVisible);
  CHECK(nearf(seen.movieRect.x, 0.0f));
  CHECK(nearf(seen.movieRect.y, 2.0f));
  CHECK(nearf(seen.movieRect.width, 64.0f));
  CHECK(nearf(seen.movieRect.height, 32.0f));

  std::vector<std::uint8_t> fb;
  CHECK(capture(renderer, fb));
  CHECK(colorNear(pixelAt(fb, 64, 5, 4), Color(255, 0, 0, 255), 0));
  CHECK(colorNear(pixelAt(fb, 64, 15, 4), Color(0, 0, 255, 255), 0));
  CHECK(colorNear(pixelAt(fb, 64, 40, 18), Color(10, 20, 30, 255), 0));

  // Callback returns false -> present returns false, endFrame still completes.
  error.clear();
  const Ps4VideoOverlayCallback failingOverlay =
      [](Renderer&, const Ps4VideoPresentContext&, std::string* err) -> bool {
    if (err != nullptr) {
      *err = "custom overlay rejected";
    }
    return false;
  };
  CHECK(!presenter.present(req, failingOverlay, &error));
  CHECK(contains(error, "overlay rejected"));
  CHECK(contains(error, "custom overlay rejected"));
  CHECK_EQ(presenter.stats().overlayCalls, 2);
  CHECK_EQ(presenter.stats().overlayDrawCalls, 2);
  CHECK_EQ(presenter.stats().overlayRejects, 1);
  CHECK_EQ(presenter.stats().presentFailures, 1);
  CHECK_EQ(presenter.stats().presents, 2);  // endFrame completed
  CHECK(!renderer.inFrame());
  CHECK(contains(presenter.lastError(), "custom overlay rejected"));

  // Callback draws with an invalid pipeline (renderer rejects the command) and
  // still returns true -> presenter detects rejected_commands.
  const Ps4VideoOverlayCallback rejectedDrawOverlay =
      [](Renderer& r, const Ps4VideoPresentContext&,
         std::string* err) -> bool {
    Rect rect;
    rect.x = 0.0f;
    rect.y = 0.0f;
    rect.width = 4.0f;
    rect.height = 4.0f;
    // The callback reports success and supplies no error text; the presenter
    // must still detect the renderer's rejected draw command.
    (void)r.drawRect(kInvalidPipeline, kInvalidTexture, rect, Color::white(),
                     UvRect::full(), nullptr);
    (void)err;
    return true;
  };
  const std::uint64_t rejectedBefore = renderer.stats().rejected_commands;
  error.clear();
  CHECK(!presenter.present(req, rejectedDrawOverlay, &error));
  CHECK(contains(error, "renderer rejected overlay draw commands"));
  CHECK_EQ(presenter.stats().overlayCalls, 3);
  CHECK_EQ(presenter.stats().overlayDrawCalls, 2);
  CHECK_EQ(presenter.stats().overlayRejects, 2);
  CHECK_EQ(presenter.stats().presentFailures, 2);
  CHECK_EQ(presenter.stats().presents, 3);
  CHECK_EQ(renderer.stats().rejected_commands, rejectedBefore + 1);
  CHECK(!renderer.inFrame());

  // No overlay callback -> counters unchanged.
  CHECK(presenter.present(req));
  CHECK_EQ(presenter.stats().overlayCalls, 3);
  CHECK_EQ(presenter.stats().presents, 4);

  CHECK(renderer.destroyPipeline(overlayPipeline, &error));
  renderer.shutdown();
}

// ---------------------------------------------------------------------------
// Explicit-time pacing: new/repeated/dropped frames, loops, backward jump,
// seek, reset, ended hold, pacing mismatches
// ---------------------------------------------------------------------------
void test_pacing_explicit_and_loops() {
  std::cout << "[test] Ps4VideoPresenter explicit-time pacing\n";

  Renderer renderer;
  CHECK(initSoftware(renderer, 64, 36));
  Ps4VideoPresenter presenter(renderer);
  std::string error;
  CHECK(presenter.configureVideo(
      makeInfo(8, 8, 24.0, 48, PixelFormat::Rgba8), &error));

  Ps4VideoPresenterRequest req;
  req.hasMediaTime = true;
  req.playing = true;
  req.opacity = 1.0;

  // Tick 1: t=0 -> frame 0 new.
  req.mediaTimeSeconds = 0.0;
  CHECK(presenter.present(req));
  Ps4VideoPresentContext ctx = presenter.lastContext();
  CHECK(ctx.configured);
  CHECK(!ctx.hasVideo);
  CHECK(ctx.frameIndex == kNoVideoFrame);
  CHECK_EQ(ctx.pacerFrameIndex, 0);
  CHECK(ctx.newFrame);
  CHECK(!ctx.repeated);
  CHECK(!ctx.ended);
  CHECK(neard(ctx.mediaTimeSeconds, 0.0));
  CHECK(neard(ctx.masterTimeSeconds, 0.0));
  CHECK_EQ(ctx.lap, 0);
  CHECK(neard(ctx.durationSeconds, 2.0));
  CHECK(ctx.movieVisible == false);
  CHECK_EQ(ctx.droppedFrames, 0);
  CHECK_EQ(presenter.stats().explicitTimeTicks, 1);
  CHECK_EQ(presenter.stats().newFrameTicks, 1);
  CHECK_EQ(presenter.stats().repeatedTicks, 0);
  CHECK_EQ(presenter.stats().movieSkips, 1);
  CHECK_EQ(presenter.stats().movieDraws, 0);
  CHECK_EQ(presenter.pacer().stats().ticks, 1);
  CHECK_EQ(presenter.pacer().stats().framesPresented, 1);

  // Tick 2: t=0.02 still frame 0 -> repeated.
  req.mediaTimeSeconds = 0.02;
  CHECK(presenter.present(req));
  ctx = presenter.lastContext();
  CHECK(!ctx.newFrame);
  CHECK(ctx.repeated);
  CHECK_EQ(ctx.pacerFrameIndex, 0);
  CHECK_EQ(ctx.droppedFrames, 0);
  CHECK_EQ(presenter.stats().explicitTimeTicks, 2);
  CHECK_EQ(presenter.stats().newFrameTicks, 1);
  CHECK_EQ(presenter.stats().repeatedTicks, 1);

  // Tick 3: t=0.05 -> frame 1 new.
  req.mediaTimeSeconds = 0.05;
  CHECK(presenter.present(req));
  ctx = presenter.lastContext();
  CHECK(ctx.newFrame);
  CHECK_EQ(ctx.pacerFrameIndex, 1);
  CHECK_EQ(presenter.stats().explicitTimeTicks, 3);
  CHECK_EQ(presenter.stats().newFrameTicks, 2);

  // Tick 4: loop boundary (loopsCrossed=1) unwraps lap and re-seeks the pacer.
  req.mediaTimeSeconds = 0.0;
  req.loopsCrossed = 1;
  CHECK(presenter.present(req));
  ctx = presenter.lastContext();
  CHECK_EQ(ctx.lap, 1);
  CHECK(neard(ctx.masterTimeSeconds, 2.0));
  CHECK_EQ(ctx.pacerFrameIndex, 0);
  CHECK(ctx.newFrame);
  CHECK(neard(presenter.masterTimeSeconds(), 2.0));
  CHECK_EQ(presenter.lap(), 1);
  CHECK_EQ(presenter.stats().loopResets, 1);
  CHECK_EQ(presenter.pacer().stats().seeks, 1);
  req.loopsCrossed = 0;

  // Tick 5: jump to t=0.125 (frame 3): frames 1,2 skipped (> allowed late 1).
  req.mediaTimeSeconds = 0.125;
  CHECK(presenter.present(req));
  ctx = presenter.lastContext();
  CHECK_EQ(ctx.pacerFrameIndex, 3);
  CHECK(ctx.newFrame);
  CHECK_EQ(ctx.droppedFrames, 2);
  CHECK_EQ(presenter.stats().droppedFrames, 2);
  CHECK(neard(ctx.masterTimeSeconds, 2.125));
  CHECK_EQ(ctx.lap, 1);

  // Tick 6: backward jump within the same lap -> timeline reset + pacer seek.
  req.mediaTimeSeconds = 0.04;
  CHECK(presenter.present(req));
  ctx = presenter.lastContext();
  CHECK_EQ(ctx.pacerFrameIndex, 0);
  CHECK(ctx.newFrame);
  CHECK_EQ(ctx.droppedFrames, 0);
  CHECK(neard(ctx.mediaTimeSeconds, 0.04));
  CHECK(neard(ctx.masterTimeSeconds, 2.04));
  CHECK_EQ(presenter.stats().timelineResets, 1);
  CHECK_EQ(presenter.pacer().stats().seeks, 2);
  CHECK_EQ(presenter.stats().newFrameTicks, 5);

  // Tick 7: repeat without reset.
  CHECK(presenter.present(req));
  ctx = presenter.lastContext();
  CHECK(ctx.repeated);
  CHECK(!ctx.newFrame);
  CHECK_EQ(ctx.pacerFrameIndex, 0);
  CHECK_EQ(presenter.stats().timelineResets, 1);

  // Tick 8: explicit seek (0.75 -> frame 18); does not count as explicit tick.
  req.seekRequested = true;
  req.seekSeconds = 0.75;
  req.hasMediaTime = true;
  req.mediaTimeSeconds = 0.04;
  const std::uint64_t explicitBeforeSeek = presenter.stats().explicitTimeTicks;
  CHECK(presenter.present(req));
  req.seekRequested = false;
  ctx = presenter.lastContext();
  CHECK_EQ(ctx.pacerFrameIndex, 18);
  CHECK(ctx.newFrame);
  CHECK_EQ(ctx.droppedFrames, 0);
  CHECK(neard(ctx.mediaTimeSeconds, 0.75));
  CHECK(neard(ctx.masterTimeSeconds, 0.75));
  CHECK_EQ(ctx.lap, 0);
  CHECK_EQ(presenter.stats().seekResets, 1);
  CHECK_EQ(presenter.stats().explicitTimeTicks, explicitBeforeSeek);
  CHECK_EQ(presenter.pacer().stats().seeks, 3);

  // Tick 9: resetTimeline restarts at 0.
  req.resetTimeline = true;
  CHECK(presenter.present(req));
  req.resetTimeline = false;
  ctx = presenter.lastContext();
  CHECK_EQ(ctx.pacerFrameIndex, 0);
  CHECK(ctx.newFrame);
  CHECK(neard(ctx.mediaTimeSeconds, 0.0));
  CHECK(neard(ctx.masterTimeSeconds, 0.0));
  CHECK_EQ(ctx.lap, 0);
  CHECK_EQ(presenter.stats().timelineResets, 2);
  CHECK_EQ(presenter.pacer().stats().seeks, 4);

  // Tick 10: ended with explicit media time -> jumps to last frame (47), holds.
  const std::uint32_t droppedBeforeEnd = presenter.stats().droppedFrames;
  req.ended = true;
  req.playing = false;
  req.mediaTimeSeconds = 0.5;
  CHECK(presenter.present(req));
  ctx = presenter.lastContext();
  CHECK(ctx.ended);
  CHECK(ctx.newFrame);
  CHECK_EQ(ctx.pacerFrameIndex, 47);
  CHECK_EQ(ctx.droppedFrames, 46);
  CHECK(neard(ctx.mediaTimeSeconds, 2.0));
  CHECK(neard(ctx.masterTimeSeconds, 0.5));
  CHECK_EQ(presenter.stats().droppedFrames, droppedBeforeEnd + 46);
  CHECK_EQ(presenter.stats().endedTicks, 1);
  CHECK(presenter.lastStep().ended);
  CHECK(presenter.lastStep().newFrame);

  // Tick 11: still ended -> held last frame repeated.
  req.mediaTimeSeconds = 2.0;
  CHECK(presenter.present(req));
  ctx = presenter.lastContext();
  CHECK(ctx.ended);
  CHECK(!ctx.newFrame);
  CHECK(ctx.repeated);
  CHECK_EQ(ctx.pacerFrameIndex, 47);
  CHECK_EQ(ctx.droppedFrames, 0);
  CHECK(neard(ctx.mediaTimeSeconds, 2.0));
  CHECK_EQ(presenter.stats().endedTicks, 2);
  CHECK_EQ(presenter.stats().repeatedTicks, 3);
  CHECK_EQ(presenter.stats().newFrameTicks, 8);
  CHECK_EQ(presenter.stats().pacingMismatches, 0);

  CHECK(contains(presenter.makeReport(),
                 "step_summary new=8 repeated=3 ended=2 dropped=48 "
                 "pacing_mismatches=0"));
  renderer.shutdown();

  // Pacing mismatch: uploaded frame 0 but the pacer selects frame 3 on the
  // first tick at t=0.125 (skips 0..2 = 3 dropped frames).
  {
    Renderer r2;
    CHECK(initSoftware(r2, 64, 36));
    Ps4VideoPresenter p2(r2);
    CHECK(p2.configureVideo(makeInfo(4, 2, 24.0, 48, PixelFormat::Rgba8)));
    OwnedFrame f0 = makeSolidRgba(4, 2, Color(1, 2, 3, 255), 0, 0.0);
    CHECK(p2.upload(f0.view()));
    Ps4VideoPresenterRequest rq;
    rq.hasMediaTime = true;
    rq.mediaTimeSeconds = 0.125;
    rq.playing = true;
    rq.opacity = 1.0;
    CHECK(p2.present(rq));
    const Ps4VideoPresentContext& c = p2.lastContext();
    CHECK_EQ(c.frameIndex, 0);
    CHECK_EQ(c.pacerFrameIndex, 3);
    CHECK(c.newFrame);
    CHECK(c.movieVisible);
    CHECK_EQ(p2.stats().pacingMismatches, 1);
    CHECK_EQ(p2.stats().droppedFrames, 3);
    // Uploading the expected frame clears the mismatch on the next tick.
    OwnedFrame f3 = makeSolidRgba(4, 2, Color(4, 5, 6, 255), 3, 0.125);
    CHECK(p2.upload(f3.view()));
    CHECK(p2.present(rq));
    CHECK(p2.lastContext().repeated);
    CHECK_EQ(p2.lastContext().pacerFrameIndex, 3);
    CHECK_EQ(p2.stats().pacingMismatches, 1);
    r2.shutdown();
  }
}

// ---------------------------------------------------------------------------
// Audio master clock priority
// ---------------------------------------------------------------------------
void test_audio_clock_priority() {
  std::cout << "[test] Ps4VideoPresenter audio clock priority\n";

  Renderer renderer;
  CHECK(initSoftware(renderer, 64, 36));
  Ps4VideoPresenter presenter(renderer);
  std::string error;
  CHECK(presenter.configureVideo(
      makeInfo(8, 8, 24.0, 48, PixelFormat::Rgba8), &error));

  dg::video::HostAudioClock clock;
  clock.setAvailable(true);
  clock.setPlaying(true);
  clock.setMediaTime(0.25);

  Ps4VideoPresenterRequest req;
  req.audioClock = &clock;
  req.hasMediaTime = true;
  req.mediaTimeSeconds = 1.5;  // must be ignored while audio is driving
  req.playing = true;
  req.opacity = 1.0;

  // Tick 1: audio clock 0.25 -> frame 6.
  CHECK(presenter.present(req));
  Ps4VideoPresentContext ctx = presenter.lastContext();
  CHECK_EQ(ctx.pacerFrameIndex, 6);
  CHECK(ctx.newFrame);
  CHECK(neard(ctx.mediaTimeSeconds, 0.25));
  CHECK(neard(ctx.masterTimeSeconds, 0.25));
  CHECK_EQ(presenter.stats().audioClockTicks, 1);
  CHECK_EQ(presenter.stats().explicitTimeTicks, 0);
  CHECK_EQ(presenter.stats().wallTimeTicks, 0);
  CHECK_EQ(presenter.stats().droppedFrames, 6);

  // Tick 2: audio clock advances to 0.5 -> frame 12 (drops 7..11 = 5).
  clock.setMediaTime(0.5);
  CHECK(presenter.present(req));
  ctx = presenter.lastContext();
  CHECK_EQ(ctx.pacerFrameIndex, 12);
  CHECK(ctx.newFrame);
  CHECK_EQ(ctx.droppedFrames, 5);
  CHECK_EQ(presenter.stats().audioClockTicks, 2);
  CHECK_EQ(presenter.stats().droppedFrames, 11);

  // Tick 3: audio clock crosses the 2.0 s loop boundary (2.25 -> lap 1,
  // local 0.25 = frame 6); pacer re-seeks.
  clock.setMediaTime(2.25);
  CHECK(presenter.present(req));
  ctx = presenter.lastContext();
  CHECK_EQ(ctx.lap, 1);
  CHECK(neard(ctx.mediaTimeSeconds, 0.25));
  CHECK(neard(ctx.masterTimeSeconds, 2.25));
  CHECK_EQ(ctx.pacerFrameIndex, 6);
  CHECK(ctx.newFrame);
  CHECK_EQ(presenter.stats().audioClockTicks, 3);
  CHECK_EQ(presenter.stats().loopResets, 1);
  CHECK_EQ(presenter.pacer().stats().seeks, 1);

  // Tick 4: audio clock goes backwards into an earlier lap -> timeline reset.
  clock.setMediaTime(0.05);
  CHECK(presenter.present(req));
  ctx = presenter.lastContext();
  CHECK_EQ(ctx.lap, 0);
  CHECK(neard(ctx.mediaTimeSeconds, 0.05));
  CHECK(neard(ctx.masterTimeSeconds, 0.05));
  CHECK_EQ(ctx.pacerFrameIndex, 1);
  CHECK(ctx.newFrame);
  CHECK_EQ(presenter.stats().timelineResets, 1);
  CHECK_EQ(presenter.pacer().stats().seeks, 2);

  // Tick 5: backward jump within the same lap -> timeline reset.
  clock.setMediaTime(0.01);
  CHECK(presenter.present(req));
  ctx = presenter.lastContext();
  CHECK_EQ(ctx.pacerFrameIndex, 0);
  CHECK(ctx.newFrame);
  CHECK_EQ(presenter.stats().timelineResets, 2);
  CHECK_EQ(presenter.pacer().stats().seeks, 3);

  // Tick 6: audio clock stops playing -> explicit clip time is used instead.
  clock.setPlaying(false);
  req.mediaTimeSeconds = 0.5;
  CHECK(presenter.present(req));
  ctx = presenter.lastContext();
  CHECK_EQ(ctx.pacerFrameIndex, 12);
  CHECK(ctx.newFrame);
  CHECK_EQ(ctx.droppedFrames, 11);
  CHECK(neard(ctx.mediaTimeSeconds, 0.5));
  CHECK(neard(ctx.masterTimeSeconds, 0.5));
  CHECK_EQ(presenter.stats().audioClockTicks, 5);
  CHECK_EQ(presenter.stats().explicitTimeTicks, 1);

  // Tick 7: audio clock unavailable -> explicit time + backward reset.
  clock.setPlaying(true);
  clock.setAvailable(false);
  req.mediaTimeSeconds = 0.0;
  CHECK(presenter.present(req));
  ctx = presenter.lastContext();
  CHECK_EQ(ctx.pacerFrameIndex, 0);
  CHECK(ctx.newFrame);
  CHECK_EQ(presenter.stats().audioClockTicks, 5);
  CHECK_EQ(presenter.stats().explicitTimeTicks, 2);
  CHECK_EQ(presenter.stats().timelineResets, 3);

  // Tick 8: ended bypasses a live audio clock and settles on the last frame.
  clock.setAvailable(true);
  clock.setPlaying(true);
  clock.setMediaTime(1.0);
  req.ended = true;
  req.playing = true;
  req.mediaTimeSeconds = 0.25;
  CHECK(presenter.present(req));
  ctx = presenter.lastContext();
  CHECK(ctx.ended);
  CHECK_EQ(ctx.pacerFrameIndex, 47);
  CHECK(ctx.newFrame);
  CHECK_EQ(ctx.droppedFrames, 46);
  CHECK(neard(ctx.mediaTimeSeconds, 2.0));
  CHECK(neard(ctx.masterTimeSeconds, 0.25));
  CHECK_EQ(presenter.stats().audioClockTicks, 5);
  CHECK_EQ(presenter.stats().explicitTimeTicks, 3);
  CHECK_EQ(presenter.stats().endedTicks, 1);

  // Tick 9: ended held frame repeated; audio clock still bypassed.
  req.mediaTimeSeconds = 2.0;
  CHECK(presenter.present(req));
  ctx = presenter.lastContext();
  CHECK(ctx.ended);
  CHECK(ctx.repeated);
  CHECK(!ctx.newFrame);
  CHECK_EQ(ctx.pacerFrameIndex, 47);
  CHECK_EQ(presenter.stats().audioClockTicks, 5);
  CHECK_EQ(presenter.stats().explicitTimeTicks, 4);
  CHECK_EQ(presenter.stats().endedTicks, 2);
  CHECK_EQ(presenter.stats().repeatedTicks, 1);

  renderer.shutdown();
}

// ---------------------------------------------------------------------------
// Wall-clock fallback
// ---------------------------------------------------------------------------
void test_wall_clock_fallback() {
  std::cout << "[test] Ps4VideoPresenter wall-clock fallback\n";

  Renderer renderer;
  CHECK(initSoftware(renderer, 64, 36));
  Ps4VideoPresenter presenter(renderer);
  CHECK(presenter.configureVideo(
      makeInfo(8, 8, 24.0, 48, PixelFormat::Rgba8)));

  Ps4VideoPresenterRequest req;
  req.playing = true;
  req.opacity = 1.0;
  req.deltaSeconds = 1.0 / 60.0;
  req.playbackRate = 1.0;

  // Ticks 1-3 at 60 Hz: 0.01667 (frame 0 new), 0.03333 (repeat 0), 0.05
  // (frame 1 new).
  CHECK(presenter.present(req));
  Ps4VideoPresentContext ctx = presenter.lastContext();
  CHECK_EQ(ctx.pacerFrameIndex, 0);
  CHECK(ctx.newFrame);
  CHECK(neard(ctx.masterTimeSeconds, 1.0 / 60.0));
  CHECK(neard(ctx.mediaTimeSeconds, 1.0 / 60.0));
  CHECK_EQ(presenter.stats().wallTimeTicks, 1);
  CHECK_EQ(presenter.stats().newFrameTicks, 1);

  CHECK(presenter.present(req));
  ctx = presenter.lastContext();
  CHECK(ctx.repeated);
  CHECK(!ctx.newFrame);
  CHECK_EQ(ctx.pacerFrameIndex, 0);
  CHECK(neard(ctx.masterTimeSeconds, 2.0 / 60.0));
  CHECK_EQ(presenter.stats().wallTimeTicks, 2);
  CHECK_EQ(presenter.stats().repeatedTicks, 1);

  CHECK(presenter.present(req));
  ctx = presenter.lastContext();
  CHECK(ctx.newFrame);
  CHECK_EQ(ctx.pacerFrameIndex, 1);
  CHECK(neard(ctx.masterTimeSeconds, 0.05));
  CHECK_EQ(presenter.stats().wallTimeTicks, 3);
  CHECK_EQ(presenter.stats().newFrameTicks, 2);

  // Paused tick: clock frozen at 0.05, frame 1 repeated.
  req.playing = false;
  req.deltaSeconds = 1.0;
  CHECK(presenter.present(req));
  ctx = presenter.lastContext();
  CHECK(ctx.paused);
  CHECK(!ctx.playing);
  CHECK(ctx.repeated);
  CHECK_EQ(ctx.pacerFrameIndex, 1);
  CHECK(neard(ctx.masterTimeSeconds, 0.05));
  CHECK_EQ(presenter.stats().wallTimeTicks, 4);
  CHECK_EQ(presenter.stats().repeatedTicks, 2);

  // Playing at 2x for 0.02 s adds 0.04 -> 0.09 = frame 2 new.
  req.playing = true;
  req.deltaSeconds = 0.02;
  req.playbackRate = 2.0;
  CHECK(presenter.present(req));
  ctx = presenter.lastContext();
  CHECK(ctx.newFrame);
  CHECK(!ctx.paused);
  CHECK_EQ(ctx.pacerFrameIndex, 2);
  CHECK(neard(ctx.masterTimeSeconds, 0.09));
  CHECK_EQ(presenter.stats().newFrameTicks, 3);
  CHECK_EQ(presenter.stats().wallTimeTicks, 5);

  // Large delta wraps the wall clock across the 2.0 s loop boundary: 2.09 ->
  // lap 1, local 0.09 (frame 2), pacer re-seeks.
  req.deltaSeconds = 2.0;
  req.playbackRate = 1.0;
  CHECK(presenter.present(req));
  ctx = presenter.lastContext();
  CHECK_EQ(ctx.lap, 1);
  CHECK(neard(ctx.masterTimeSeconds, 2.09));
  CHECK(neard(ctx.mediaTimeSeconds, 0.09));
  CHECK_EQ(ctx.pacerFrameIndex, 2);
  CHECK(ctx.newFrame);
  CHECK_EQ(presenter.stats().loopResets, 1);
  CHECK_EQ(presenter.pacer().stats().seeks, 1);
  CHECK_EQ(presenter.stats().newFrameTicks, 4);

  // Non-finite delta and invalid rate are sanitized (dt=0, rate=1).
  req.deltaSeconds = std::numeric_limits<double>::quiet_NaN();
  req.playbackRate = 0.0;
  CHECK(presenter.present(req));
  ctx = presenter.lastContext();
  CHECK(ctx.repeated);
  CHECK_EQ(ctx.pacerFrameIndex, 2);
  CHECK(neard(ctx.masterTimeSeconds, 2.09));
  CHECK_EQ(presenter.stats().wallTimeTicks, 7);
  CHECK_EQ(presenter.stats().repeatedTicks, 3);

  // Negative delta is clamped to zero as well.
  req.deltaSeconds = -5.0;
  req.playbackRate = 1.0;
  CHECK(presenter.present(req));
  ctx = presenter.lastContext();
  CHECK(ctx.repeated);
  CHECK_EQ(ctx.pacerFrameIndex, 2);
  CHECK(neard(ctx.masterTimeSeconds, 2.09));
  CHECK_EQ(presenter.stats().wallTimeTicks, 8);
  CHECK_EQ(presenter.stats().repeatedTicks, 4);
  CHECK_EQ(presenter.stats().pacingMismatches, 0);

  renderer.shutdown();
}

// ---------------------------------------------------------------------------
// Seek clamping, timeline reset precedence, explicit backward jump
// ---------------------------------------------------------------------------
void test_seek_and_reset_paths() {
  std::cout << "[test] Ps4VideoPresenter seek / reset paths\n";

  Renderer renderer;
  CHECK(initSoftware(renderer, 64, 36));
  Ps4VideoPresenter presenter(renderer);
  CHECK(presenter.configureVideo(
      makeInfo(8, 8, 10.0, 10, PixelFormat::Rgba8)));  // duration 1.0 s

  Ps4VideoPresenterRequest req;
  req.opacity = 1.0;

  // Negative seek clamps to 0.
  req.seekRequested = true;
  req.seekSeconds = -5.0;
  CHECK(presenter.present(req));
  Ps4VideoPresentContext ctx = presenter.lastContext();
  CHECK_EQ(ctx.pacerFrameIndex, 0);
  CHECK(ctx.newFrame);
  CHECK(neard(ctx.mediaTimeSeconds, 0.0));
  CHECK(neard(ctx.masterTimeSeconds, 0.0));
  CHECK_EQ(presenter.stats().seekResets, 1);

  // Seek past duration clamps to duration -> last frame, ended step, no drops.
  req.seekSeconds = 99.0;
  CHECK(presenter.present(req));
  req.seekRequested = false;
  ctx = presenter.lastContext();
  CHECK_EQ(ctx.pacerFrameIndex, 9);
  CHECK(ctx.newFrame);
  CHECK_EQ(ctx.droppedFrames, 0);
  CHECK(neard(ctx.mediaTimeSeconds, 1.0));
  CHECK(neard(ctx.masterTimeSeconds, 1.0));
  CHECK(presenter.lastStep().ended);
  CHECK_EQ(presenter.stats().endedTicks, 1);
  CHECK_EQ(presenter.stats().seekResets, 2);
  CHECK_EQ(presenter.stats().droppedFrames, 0);

  // Explicit backward jump: timeline reset re-seeks the pacer to frame 2.
  req.hasMediaTime = true;
  req.mediaTimeSeconds = 0.2;
  CHECK(presenter.present(req));
  ctx = presenter.lastContext();
  CHECK_EQ(ctx.pacerFrameIndex, 2);
  CHECK(ctx.newFrame);
  CHECK(neard(ctx.mediaTimeSeconds, 0.2));
  CHECK(neard(ctx.masterTimeSeconds, 0.2));
  CHECK_EQ(presenter.stats().timelineResets, 1);
  CHECK_EQ(presenter.stats().explicitTimeTicks, 1);

  // resetTimeline alone restarts at 0.
  req.mediaTimeSeconds = 0.2;
  req.resetTimeline = true;
  CHECK(presenter.present(req));
  req.resetTimeline = false;
  ctx = presenter.lastContext();
  CHECK_EQ(ctx.pacerFrameIndex, 0);
  CHECK(ctx.newFrame);
  CHECK(neard(ctx.mediaTimeSeconds, 0.0));
  CHECK(neard(ctx.masterTimeSeconds, 0.0));
  CHECK_EQ(presenter.stats().timelineResets, 2);
  CHECK_EQ(presenter.stats().explicitTimeTicks, 1);

  // Combined resetTimeline + seekRequested: reset applies first, then the seek
  // target wins (0.55 s -> frame 5).
  req.mediaTimeSeconds = 0.2;
  req.resetTimeline = true;
  req.seekRequested = true;
  req.seekSeconds = 0.55;
  CHECK(presenter.present(req));
  req.seekRequested = false;
  req.resetTimeline = false;
  ctx = presenter.lastContext();
  CHECK_EQ(ctx.pacerFrameIndex, 5);
  CHECK(ctx.newFrame);
  CHECK(neard(ctx.mediaTimeSeconds, 0.55));
  CHECK(neard(ctx.masterTimeSeconds, 0.55));
  CHECK_EQ(presenter.stats().timelineResets, 3);
  CHECK_EQ(presenter.stats().seekResets, 3);
  CHECK_EQ(presenter.stats().explicitTimeTicks, 1);

  // usesUploadedFrame flag: no unrelated pacing mismatch with a frame uploaded.
  renderer.shutdown();
}

// ---------------------------------------------------------------------------
// drawMovie / opacity / clear color controls
// ---------------------------------------------------------------------------
void test_draw_controls_and_clear_color() {
  std::cout << "[test] Ps4VideoPresenter draw controls + clear color\n";

  Renderer renderer;
  CHECK(initSoftware(renderer, 64, 36));
  std::string error;

  // drawMovie=false: only clear + overlay are drawn.
  {
    Ps4VideoPresenterConfig config;
    config.clearColor = Color(10, 20, 30, 255);
    config.drawMovie = false;
    config.movieFilter = FilterMode::Nearest;
    Ps4VideoPresenter presenter(renderer, config);
    CHECK(presenter.configureVideo(
        makeInfo(8, 8, 10.0, 10, PixelFormat::Rgba8), &error));
    OwnedFrame movie = makeSolidRgba(8, 8, Color(255, 0, 0, 255), 0, 0.0);
    CHECK(presenter.upload(movie.view(), &error));

    PipelineDesc desc;
    desc.blend = BlendMode::None;
    desc.filter = FilterMode::Nearest;
    desc.wrap = WrapMode::Clamp;
    const PipelineId pipeline = renderer.createPipeline(desc, &error);
    CHECK(pipeline != kInvalidPipeline);

    bool overlaySawMovieHidden = false;
    bool overlaySawNoRect = false;
    const Ps4VideoOverlayCallback overlay =
        [&](Renderer& r, const Ps4VideoPresentContext& context,
            std::string* err) -> bool {
      overlaySawMovieHidden = !context.movieVisible;
      overlaySawNoRect = context.movieRect.width == 0.0f &&
                         context.movieRect.height == 0.0f;
      Rect rect;
      rect.x = 0.0f;
      rect.y = 0.0f;
      rect.width = 8.0f;
      rect.height = 8.0f;
      return r.drawRect(pipeline, kInvalidTexture, rect,
                        Color(0, 255, 0, 255), UvRect::full(), err);
    };
    Ps4VideoPresenterRequest req;
    req.hasMediaTime = true;
    req.mediaTimeSeconds = 0.0;
    req.playing = true;
    req.opacity = 1.0;
    CHECK(presenter.present(req, overlay, &error));
    const Ps4VideoPresentContext& ctx = presenter.lastContext();
    CHECK(!ctx.movieVisible);
    CHECK(ctx.hasVideo);
    CHECK(ctx.frameIndex == 0);
    CHECK_EQ(ctx.pacerFrameIndex, 0);
    CHECK(overlaySawMovieHidden);
    CHECK(overlaySawNoRect);
    CHECK_EQ(presenter.stats().movieDraws, 0);
    CHECK_EQ(presenter.stats().movieSkips, 1);
    CHECK_EQ(presenter.stats().overlayDrawCalls, 1);
    CHECK_EQ(renderer.stats().draw_calls, 1);

    std::vector<std::uint8_t> fb;
    CHECK(capture(renderer, fb));
    CHECK(colorNear(pixelAt(fb, 64, 2, 2), Color(0, 255, 0, 255), 0));
    CHECK(colorNear(pixelAt(fb, 64, 32, 18), Color(10, 20, 30, 255), 0));

    const std::string report = presenter.makeReport();
    CHECK(contains(report, "filters=nearest draw_movie=0\n"));

    CHECK(renderer.destroyPipeline(pipeline, &error));
  }

  // Default presenter: opacity clamps and tint alpha.
  {
    Ps4VideoPresenter presenter(renderer);
    CHECK(presenter.configureVideo(
        makeInfo(8, 8, 10.0, 10, PixelFormat::Rgba8), &error));
    OwnedFrame movie = makeSolidRgba(8, 8, Color(200, 100, 50, 255), 0, 0.0);
    CHECK(presenter.upload(movie.view(), &error));

    Ps4VideoPresenterRequest req;
    req.hasMediaTime = true;
    req.mediaTimeSeconds = 0.0;
    req.playing = true;

    // opacity 0 -> movie skipped, overlay still allowed.
    req.opacity = 0.0;
    int overlayCalls = 0;
    const Ps4VideoOverlayCallback countOverlay =
        [&](Renderer&, const Ps4VideoPresentContext&,
            std::string*) -> bool {
      ++overlayCalls;
      return true;
    };
    CHECK(presenter.present(req, countOverlay, &error));
    CHECK_EQ(overlayCalls, 1);
    CHECK(!presenter.lastContext().movieVisible);
    CHECK(presenter.lastContext().opacity == 0.0);
    CHECK_EQ(presenter.lastContext().movieRect.width, 0.0f);
    CHECK_EQ(presenter.stats().movieSkips, 1);
    CHECK_EQ(presenter.stats().movieDraws, 0);
    std::vector<std::uint8_t> fb;
    CHECK(capture(renderer, fb));
    CHECK(colorNear(pixelAt(fb, 64, 32, 18), Color(0, 0, 0, 255), 0));

    // NaN opacity clamps to 0.
    req.opacity = std::numeric_limits<double>::quiet_NaN();
    CHECK(presenter.present(req));
    CHECK(presenter.lastContext().opacity == 0.0);
    CHECK(!presenter.lastContext().movieVisible);
    CHECK_EQ(presenter.stats().movieSkips, 2);

    // opacity > 1 clamps to 1.
    req.opacity = 5.0;
    CHECK(presenter.present(req));
    CHECK(presenter.lastContext().opacity == 1.0);
    CHECK(presenter.lastContext().movieVisible);
    CHECK_EQ(presenter.stats().movieDraws, 1);
    CHECK(capture(renderer, fb));
    CHECK(colorNear(pixelAt(fb, 64, 32, 18), Color(200, 100, 50, 255), 0));

    // 0.5 -> tint alpha 128 over black.
    req.opacity = 0.5;
    CHECK(presenter.present(req));
    CHECK(presenter.lastContext().opacity == 0.5);
    CHECK(capture(renderer, fb));
    CHECK(colorNear(pixelAt(fb, 64, 32, 18), Color(100, 50, 25, 255), 1));

    const std::string report = presenter.makeReport();
    CHECK(contains(report, "filters=linear draw_movie=1\n"));
  }

  renderer.shutdown();
}

// ---------------------------------------------------------------------------
// fix05 helper agent-39 (round 2): production frame order (ps4_entry.cpp /
// ps4_runtime_ports.cpp) invokes RuntimeEngine::tick ->
// MoviePresentationService::tick inside the overlay callback, after the movie
// quad was drawn and before endFrame. A fullscreen movie ending with
// KeepOnEnd=false closes VideoPlayer there -> onVideoClosed() ->
// destroyTexture() mid-frame. The presenter must finish the current frame
// cleanly (endFrame still runs) so the GNM backend can defer the device
// release (see test_gnm_texture_retirement_lifetime in test_ps4_gnm_backend).
// ---------------------------------------------------------------------------
void test_overlay_closes_movie_reentrant() {
  std::cout << "[test] Ps4VideoPresenter overlay callback closes movie mid-frame\n";

  Renderer renderer;
  CHECK(initSoftware(renderer, 64, 36));
  std::string error;

  Ps4VideoPresenter presenter(renderer);
  CHECK(presenter.configureVideo(
      makeInfo(8, 8, 10.0, 10, PixelFormat::Rgba8), &error));
  OwnedFrame movie = makeSolidRgba(8, 8, Color(200, 100, 50, 255), 0, 0.0);
  CHECK(presenter.upload(movie.view(), &error));
  CHECK_EQ(renderer.stats().live_textures, 1);

  Ps4VideoPresenterRequest req;
  req.hasMediaTime = true;
  req.mediaTimeSeconds = 0.0;
  req.playing = true;
  req.opacity = 1.0;

  bool overlay_saw_open_frame = false;
  bool overlay_saw_movie = false;
  const Ps4VideoOverlayCallback closingOverlay =
      [&](Renderer& r, const Ps4VideoPresentContext& ctx,
          std::string*) -> bool {
    overlay_saw_open_frame = r.inFrame();
    overlay_saw_movie = ctx.hasVideo && ctx.movieVisible && ctx.opacity > 0.0;
    presenter.onVideoClosed();  // production: VideoPlayer::close inside tick
    return true;
  };
  error.clear();
  CHECK(presenter.present(req, closingOverlay, &error));
  CHECK(error.empty());
  CHECK(overlay_saw_open_frame);
  CHECK(overlay_saw_movie);

  // The frame still completed with the movie draw it had already recorded.
  CHECK_EQ(renderer.stats().frame_index, 1);
  CHECK(!renderer.inFrame());
  CHECK(!renderer.stats().in_frame);
  CHECK_EQ(presenter.stats().overlayCalls, 1);
  CHECK_EQ(presenter.stats().movieDraws, 1);
  CHECK_EQ(presenter.stats().closedCalls, 1);
  CHECK_EQ(presenter.stats().textureDestroys, 1);
  CHECK_EQ(presenter.stats().presents, 1);
  CHECK_EQ(presenter.stats().presentFailures, 0);
  CHECK_EQ(presenter.stats().endFailures, 0);

  // The close is visible to the next tick; the following frame draws no movie.
  CHECK(!presenter.isConfigured());
  CHECK(!presenter.hasFrame());
  CHECK(presenter.textureId() == kInvalidTexture);
  CHECK_EQ(renderer.stats().live_textures, 0);
  error.clear();
  CHECK(presenter.present(req, {}, &error));
  CHECK(error.empty());
  CHECK_EQ(renderer.stats().frame_index, 2);
  CHECK_EQ(presenter.stats().movieSkips, 1);
  CHECK_EQ(presenter.stats().presents, 2);
  CHECK_EQ(renderer.stats().live_textures, 0);
  renderer.shutdown();
}

// ---------------------------------------------------------------------------
// onVideoClosed, destructor cleanup, uninitialized renderer, makeReport
// ---------------------------------------------------------------------------
void test_lifecycle_and_report() {
  std::cout << "[test] Ps4VideoPresenter close/destructor/report\n";

  Renderer renderer;
  CHECK(initSoftware(renderer, 64, 36));
  std::string error;

  {
    Ps4VideoPresenter presenter(renderer);
    CHECK(presenter.configureVideo(
        makeInfo(8, 8, 10.0, 10, PixelFormat::Rgba8), &error));
    OwnedFrame movie = makeSolidRgba(8, 8, Color(200, 100, 50, 255), 0, 0.0);
    CHECK(presenter.upload(movie.view(), &error));
    Ps4VideoPresenterRequest req;
    req.hasMediaTime = true;
    req.mediaTimeSeconds = 0.0;
    req.playing = true;
    req.opacity = 1.0;
    CHECK(presenter.present(req, {}, &error));
    CHECK_EQ(renderer.stats().live_textures, 1);
    CHECK_EQ(renderer.stats().live_pipelines, 1);
    CHECK_EQ(presenter.stats().presents, 1);
    CHECK_EQ(presenter.stats().movieDraws, 1);
    CHECK_EQ(presenter.stats().textureCreates, 1);

    // onVideoClosed releases the texture, resets video/pacer/timeline state,
    // keeps the cached pipeline and cumulative stats.
    presenter.onVideoClosed();
    CHECK(!presenter.hasFrame());
    CHECK(presenter.textureId() == kInvalidTexture);
    CHECK_EQ(presenter.textureWidth(), 0);
    CHECK_EQ(presenter.textureHeight(), 0);
    CHECK(!presenter.isConfigured());
    CHECK_EQ(presenter.videoInfo().width, 0);
    CHECK_EQ(presenter.videoInfo().height, 0);
    CHECK(!presenter.pacer().configured());
    CHECK(neard(presenter.masterTimeSeconds(), 0.0));
    CHECK(neard(presenter.localTimeSeconds(), 0.0));
    CHECK_EQ(presenter.lap(), 0);
    CHECK(!presenter.lastContext().configured);
    CHECK(!presenter.lastContext().hasVideo);
    CHECK(presenter.lastContext().frameIndex == kNoVideoFrame);
    CHECK_EQ(presenter.stats().closedCalls, 1);
    CHECK_EQ(presenter.stats().textureDestroys, 1);
    CHECK_EQ(presenter.stats().uploads, 1);
    CHECK_EQ(presenter.stats().presents, 1);
    CHECK_EQ(presenter.stats().movieDraws, 1);
    CHECK_EQ(renderer.stats().live_textures, 0);
    CHECK_EQ(renderer.stats().live_pipelines, 1);

    // Present after close: no movie, still completes a frame.
    const std::uint64_t skipsBefore = presenter.stats().movieSkips;
    CHECK(presenter.present(req, {}, &error));
    CHECK_EQ(presenter.stats().movieSkips, skipsBefore + 1);
    CHECK_EQ(presenter.stats().presents, 2);
    const Ps4VideoPresentContext& ctx = presenter.lastContext();
    CHECK(!ctx.configured);
    CHECK(!ctx.hasVideo);
    CHECK(ctx.frameIndex == kNoVideoFrame);
    CHECK(ctx.pacerFrameIndex == kNoVideoFrame);

    // Report covers the ownership/queue contract and zero-error state.
    const std::string report = presenter.makeReport();
    CHECK(contains(report, "ps4_video_presenter\n"));
    CHECK(contains(report, "backend=software\n"));
    CHECK(contains(report, "configured=0\n"));
    CHECK(contains(report, "video_format=rgba8 width=0 height=0 fps=0.000 "
                           "frames=0 duration=0.000000\n"));
    CHECK(contains(report, "videoout_owner=gnm_device "
                           "videoout_opens_by_presenter=0 "
                           "flip_queue=gnm_device_async_triple_buffer\n"));
    CHECK(contains(report, "filters=linear draw_movie=1\n"));
    CHECK(!contains(report, "last_error="));
  }
  // Destructor destroyed the texture and cached movie pipeline.
  CHECK_EQ(renderer.stats().live_textures, 0);
  CHECK_EQ(renderer.stats().live_pipelines, 0);
  renderer.shutdown();

  // Detailed report with YUV upload + overlay + timeline/pacer counters.
  {
    Renderer r2;
    CHECK(initSoftware(r2, 64, 36));
    Ps4VideoPresenter presenter(r2);
    CHECK(presenter.configureVideo(
        makeInfo(16, 8, 24.0, 48, PixelFormat::Yuv420p), &error));
    OwnedFrame yuv = makeYuv420Solid(4, 4, 235, 128, 128, 3, 0.5);
    CHECK(presenter.upload(yuv.view(), &error));

    PipelineDesc desc;
    desc.blend = BlendMode::None;
    desc.filter = FilterMode::Nearest;
    desc.wrap = WrapMode::Clamp;
    const PipelineId pipeline = r2.createPipeline(desc, &error);
    CHECK(pipeline != kInvalidPipeline);
    const Ps4VideoOverlayCallback overlay =
        [&](Renderer& r, const Ps4VideoPresentContext&,
            std::string* err) -> bool {
      Rect rect;
      rect.x = 0.0f;
      rect.y = 0.0f;
      rect.width = 4.0f;
      rect.height = 4.0f;
      return r.drawRect(pipeline, kInvalidTexture, rect,
                        Color::white(), UvRect::full(), err);
    };
    Ps4VideoPresenterRequest req;
    req.hasMediaTime = true;
    req.mediaTimeSeconds = 0.0;
    req.playing = true;
    req.opacity = 1.0;
    CHECK(presenter.present(req, overlay, &error));

    const std::string report = presenter.makeReport();
    CHECK(contains(report, "ps4_video_presenter\n"));
    CHECK(contains(report, "backend=software\n"));
    CHECK(contains(report, "configured=1\n"));
    CHECK(contains(report, "video_format=yuv420p width=16 height=8 fps=24.000 "
                           "frames=48 duration=2.000000\n"));
    CHECK(contains(report, "has_frame=1 last_frame=3 uploaded_media_time=0.500000"));
    CHECK(contains(report, "timeline master=0.000000 local=0.000000 lap=0 "
                           "step_frame=0 step_new=1 step_repeated=0 "
                           "step_ended=0 step_dropped=0\n"));
    CHECK(contains(report, "uploads=1 rgba=0 yuv=1 upload_failures=0\n"));
    CHECK(contains(report,
                   "texture_creates=1 texture_updates=0 texture_destroys=0\n"));
    CHECK(contains(report, "presents=1 present_failures=0 movie_draws=1 "
                           "movie_skips=0 movie_draw_failures=0\n"));
    CHECK(contains(report, "overlay_calls=1 overlay_draw_calls=1 "
                           "overlay_rejects=0 begin_failures=0 "
                           "end_failures=0\n"));
    CHECK(contains(report, "configure_calls=1 closed_calls=0\n"));
    CHECK(contains(report, "ticks audio=0 explicit=1 wall=0 seeks=0 "
                           "loop_resets=0 timeline_resets=0\n"));
    CHECK(contains(report, "pacer ticks=1 frames_presented=1 repeated=0 "
                           "dropped=0 ended=0 late=0 seeks=0\n"));
    CHECK(contains(report, "videoout_owner=gnm_device "
                           "videoout_opens_by_presenter=0 "
                           "flip_queue=gnm_device_async_triple_buffer\n"));
    CHECK(!contains(report, "last_error="));

    // A failed upload records last_error in the report.
    VideoFrameView bad;
    CHECK(!presenter.upload(bad, &error));
    const std::string failedReport = presenter.makeReport();
    CHECK(contains(failedReport, "upload_failures=1"));
    CHECK(contains(failedReport, "last_error=ps4 video presenter: "));

    CHECK(contains(presenter.makeReport(), "overlay_calls=1"));
    CHECK(r2.destroyPipeline(pipeline, &error));
    r2.shutdown();
  }

  // Destructor is safe after the renderer has been shut down first.
  {
    Renderer r3;
    CHECK(initSoftware(r3, 32, 32));
    auto presenter = std::make_unique<Ps4VideoPresenter>(r3);
    CHECK(presenter->configureVideo(
        makeInfo(4, 4, 24.0, 8, PixelFormat::Rgba8), &error));
    OwnedFrame movie = makeSolidRgba(4, 4, Color::white(), 0, 0.0);
    CHECK(presenter->upload(movie.view(), &error));
    r3.shutdown();
    CHECK(!r3.isInitialized());
    presenter.reset();  // must not touch a shut-down renderer
    CHECK(presenter == nullptr);
  }

  // Uninitialized renderer: upload and present fail cleanly.
  {
    Renderer uninit;
    Ps4VideoPresenter presenter(uninit);
    OwnedFrame movie = makeSolidRgba(4, 2, Color::white(), 0, 0.0);
    error.clear();
    CHECK(!presenter.upload(movie.view(), &error));
    CHECK(contains(error, "renderer is not initialized"));
    CHECK_EQ(presenter.stats().uploadFailures, 1);
    CHECK(!presenter.hasFrame());
    error.clear();
    CHECK(presenter.configureVideo(
        makeInfo(4, 2, 24.0, 2, PixelFormat::Rgba8), &error));
    Ps4VideoPresenterRequest req;
    req.hasMediaTime = true;
    req.mediaTimeSeconds = 0.0;
    req.opacity = 1.0;
    error.clear();
    CHECK(!presenter.present(req, {}, &error));
    CHECK(contains(error, "renderer is not initialized"));
    CHECK_EQ(presenter.stats().presentFailures, 1);
    CHECK_EQ(presenter.stats().presents, 0);
    const std::string report = presenter.makeReport();
    CHECK(contains(report, "backend=none\n"));
    CHECK(contains(report, "videoout_owner=gnm_device "
                           "videoout_opens_by_presenter=0 "
                           "flip_queue=gnm_device_async_triple_buffer\n"));
  }
}

void test_convert_frame_helper_sanity() {
  std::cout << "[test] videoFrameToRgba8 shared helper sanity\n";
  // The presenter relies on the shared converter for YUV planes; assert the
  // expected BT.709 limited white/black constants used by the render probes.
  OwnedFrame white = makeYuv420Solid(2, 2, 235, 128, 128);
  std::vector<std::uint8_t> rgba;
  std::string error;
  CHECK(dg::video::videoFrameToRgba8(white.view(), &rgba, &error));
  CHECK(rgba.size() == 16);
  CHECK(rgba[0] == 255 && rgba[1] == 255 && rgba[2] == 255 && rgba[3] == 255);
  OwnedFrame black = makeYuv420Solid(2, 2, 16, 128, 128);
  CHECK(dg::video::videoFrameToRgba8(black.view(), &rgba, &error));
  CHECK(rgba[0] == 0 && rgba[1] == 0 && rgba[2] == 0 && rgba[3] == 255);
}

}  // namespace

int main() {
  test_fit_rect();
  test_config_validation();
  test_upload_and_render();
  test_yuv_options_passthrough();
  test_overlay();
  test_pacing_explicit_and_loops();
  test_audio_clock_priority();
  test_wall_clock_fallback();
  test_seek_and_reset_paths();
  test_draw_controls_and_clear_color();
  test_overlay_closes_movie_reentrant();
  test_lifecycle_and_report();
  test_convert_frame_helper_sanity();

  std::cout << "\nSummary: " << g_checks << " checks, " << g_failures
            << " failures\n";
  if (g_failures == 0) {
    std::cout << "[PASS] dg_ps4_video_presenter_tests\n";
  } else {
    std::cout << "[FAIL] dg_ps4_video_presenter_tests\n";
  }
  return g_failures == 0 ? 0 : 1;
}
