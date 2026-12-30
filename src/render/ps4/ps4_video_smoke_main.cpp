// PS4 unified video presenter smoke driver (task s10).
//
// Drives dg::render::Renderer with BackendKind::Ps4Gcm through
// dg::render::ps4::Ps4VideoPresenter for a small number of display ticks:
//   * generates synthetic color-bar frames in YUV420p (default), NV12 or
//     RGBA8 with a moving white band so motion is visible on a capture card;
//   * uploads each frame through the presenter's VideoFrameUploader contract
//     (YUV420p/NV12 are converted to RGBA8 by dg_video::videoFrameToRgba8);
//   * presents the movie aspect-fit with the shared explicit-timeline
//     Ps4FramePacer and a software UI overlay callback (dark bottom bar +
//     moving white marker) drawn inside the same beginFrame/endFrame;
//   * relies on the GNM device for the single sceVideoOut handle and the
//     three-buffer asynchronous flip queue.
//
// Intended to run on a PS4 console (OpenOrbis + OpenGNM + PSBC shader
// binaries) once the package contains:
//   /app0/assets/shaders/clear.frag.sb
//   /app0/assets/shaders/dg_2d.vert.sb
//   /app0/assets/shaders/dg_2d.frag.sb
//
// On a host build BackendKind::Ps4Gcm resolves to the nullptr hook and the
// program prints the hook error and exits 2.
//
// Exit codes: 0 success, 1 usage error, 2 renderer init failure,
// 3 configure/upload/present/stats verification failure.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

#include "render/backend.h"
#include "render/ps4/ps4_video_presenter.h"
#include "render/renderer.h"

#if defined(_WIN32)
static bool set_shader_dir_env(const char* dir) {
  return _putenv_s("DG_PS4_SHADER_DIR", dir) == 0;
}
#else
static bool set_shader_dir_env(const char* dir) {
  return setenv("DG_PS4_SHADER_DIR", dir, 1) == 0;
}
#endif

namespace {

using dg::render::Color;
using dg::render::FilterMode;
using dg::render::PipelineDesc;
using dg::render::PipelineId;
using dg::render::Rect;
using dg::render::Renderer;
using dg::render::TextureId;
using dg::render::UvRect;
using dg::render::ps4::Ps4VideoPresenter;
using dg::render::ps4::Ps4VideoPresentContext;
using dg::render::ps4::Ps4VideoPresenterConfig;
using dg::render::ps4::Ps4VideoPresenterRequest;

constexpr std::uint32_t kMovieWidth = 320;
constexpr std::uint32_t kMovieHeight = 180;
constexpr std::uint32_t kBarCount = 8;

std::uint8_t clampByte(double value) {
  if (!(value > 0.0)) {
    return 0;
  }
  if (value >= 255.0) {
    return 255;
  }
  return static_cast<std::uint8_t>(value + 0.5);
}

// BT.709 limited-range RGB -> YCbCr (matches the presenter's default YUV
// conversion options in the opposite direction).
void rgbToYuv(std::uint8_t r, std::uint8_t g, std::uint8_t b, std::uint8_t* y,
              std::uint8_t* u, std::uint8_t* v) {
  const double rf = r / 255.0;
  const double gf = g / 255.0;
  const double bf = b / 255.0;
  const double luma = 0.2126 * rf + 0.7152 * gf + 0.0722 * bf;
  const double cb = -0.114572 * rf - 0.385428 * gf + 0.5 * bf;
  const double cr = 0.5 * rf - 0.454153 * gf - 0.045847 * bf;
  *y = clampByte(16.0 + 219.0 * luma);
  *u = clampByte(128.0 + 224.0 * cb);
  *v = clampByte(128.0 + 224.0 * cr);
}

Color barColor(std::uint32_t bar) {
  static const Color kPalette[kBarCount] = {
      Color(235, 235, 235), Color(235, 235, 16), Color(16, 235, 235),
      Color(16, 235, 16),   Color(235, 16, 235), Color(235, 16, 16),
      Color(16, 16, 235),   Color(16, 16, 16),
  };
  return kPalette[bar % kBarCount];
}

struct SyntheticFrame {
  dg::video::PixelFormat format = dg::video::PixelFormat::Yuv420p;
  std::uint32_t width = 0;
  std::uint32_t height = 0;
  std::vector<std::uint8_t> p0;
  std::vector<std::uint8_t> p1;
  std::vector<std::uint8_t> p2;

  dg::video::VideoFrameView view(std::uint32_t frameIndex,
                                 double mediaTimeSeconds) const {
    dg::video::VideoFrameView out;
    out.width = width;
    out.height = height;
    out.format = format;
    out.frameIndex = frameIndex;
    out.frameTimestampSeconds = mediaTimeSeconds;
    out.mediaTimeSeconds = mediaTimeSeconds;
    out.data = p0.data();
    out.sizeBytes = p0.size();
    if (format == dg::video::PixelFormat::Yuv420p) {
      out.stride = width;
      out.data2 = p1.data();
      out.stride2 = width / 2u;
      out.sizeBytes2 = p1.size();
      out.data3 = p2.data();
      out.stride3 = width / 2u;
      out.sizeBytes3 = p2.size();
    } else if (format == dg::video::PixelFormat::Nv12) {
      out.stride = width;
      out.data2 = p1.data();
      out.stride2 = width;
      out.sizeBytes2 = p1.size();
    } else {
      out.stride = width * 4u;
    }
    return out;
  }
};

void buildSyntheticFrame(dg::video::PixelFormat format, std::uint32_t frameIndex,
                         std::uint32_t width, std::uint32_t height,
                         SyntheticFrame* out) {
  out->format = format;
  out->width = width;
  out->height = height;
  out->p1.clear();
  out->p2.clear();
  const std::uint32_t bandWidth = std::max<std::uint32_t>(8u, width / 16u);
  const std::uint32_t bandStart = (frameIndex * bandWidth) % width;
  const auto inBand = [&](std::uint32_t x) {
    const std::uint32_t offset = (x + width - bandStart) % width;
    return offset < bandWidth;
  };
  const auto barIndex = [&](std::uint32_t x) {
    return std::min(kBarCount - 1u, (x * kBarCount) / width);
  };

  if (format == dg::video::PixelFormat::Rgba8) {
    out->p0.resize(static_cast<std::size_t>(width) * height * 4u);
    for (std::uint32_t y = 0; y < height; ++y) {
      for (std::uint32_t x = 0; x < width; ++x) {
        const Color c = inBand(x) ? Color(255, 255, 255) : barColor(barIndex(x));
        const std::size_t i = (static_cast<std::size_t>(y) * width + x) * 4u;
        out->p0[i + 0] = c.r;
        out->p0[i + 1] = c.g;
        out->p0[i + 2] = c.b;
        out->p0[i + 3] = 255;
      }
    }
    return;
  }

  out->p0.resize(static_cast<std::size_t>(width) * height);
  for (std::uint32_t y = 0; y < height; ++y) {
    for (std::uint32_t x = 0; x < width; ++x) {
      std::uint8_t Y = 0;
      std::uint8_t U = 0;
      std::uint8_t V = 0;
      if (inBand(x)) {
        rgbToYuv(255, 255, 255, &Y, &U, &V);
      } else {
        const Color c = barColor(barIndex(x));
        rgbToYuv(c.r, c.g, c.b, &Y, &U, &V);
      }
      out->p0[static_cast<std::size_t>(y) * width + x] = Y;
    }
  }

  const std::uint32_t chromaWidth = width / 2u;
  const std::uint32_t chromaHeight = height / 2u;
  if (format == dg::video::PixelFormat::Yuv420p) {
    out->p1.resize(static_cast<std::size_t>(chromaWidth) * chromaHeight);
    out->p2.resize(static_cast<std::size_t>(chromaWidth) * chromaHeight);
    for (std::uint32_t cy = 0; cy < chromaHeight; ++cy) {
      for (std::uint32_t cx = 0; cx < chromaWidth; ++cx) {
        const std::uint32_t x = cx * 2u;
        std::uint8_t Y = 0;
        std::uint8_t U = 0;
        std::uint8_t V = 0;
        if (inBand(x)) {
          rgbToYuv(255, 255, 255, &Y, &U, &V);
        } else {
          const Color c = barColor(barIndex(x));
          rgbToYuv(c.r, c.g, c.b, &Y, &U, &V);
        }
        const std::size_t i = static_cast<std::size_t>(cy) * chromaWidth + cx;
        out->p1[i] = U;
        out->p2[i] = V;
      }
    }
  } else {
    // NV12 interleaved U,V pairs.
    out->p1.resize(static_cast<std::size_t>(width) * chromaHeight);
    for (std::uint32_t cy = 0; cy < chromaHeight; ++cy) {
      for (std::uint32_t cx = 0; cx < chromaWidth; ++cx) {
        const std::uint32_t x = cx * 2u;
        std::uint8_t Y = 0;
        std::uint8_t U = 0;
        std::uint8_t V = 0;
        if (inBand(x)) {
          rgbToYuv(255, 255, 255, &Y, &U, &V);
        } else {
          const Color c = barColor(barIndex(x));
          rgbToYuv(c.r, c.g, c.b, &Y, &U, &V);
        }
        const std::size_t i =
            (static_cast<std::size_t>(cy) * width + cx * 2u);
        out->p1[i + 0] = U;
        out->p1[i + 1] = V;
      }
    }
  }
}

bool parseFormat(const char* text, dg::video::PixelFormat* out) {
  if (std::strcmp(text, "yuv420p") == 0) {
    *out = dg::video::PixelFormat::Yuv420p;
    return true;
  }
  if (std::strcmp(text, "nv12") == 0) {
    *out = dg::video::PixelFormat::Nv12;
    return true;
  }
  if (std::strcmp(text, "rgba8") == 0) {
    *out = dg::video::PixelFormat::Rgba8;
    return true;
  }
  return false;
}

}  // namespace

int main(int argc, char** argv) {
  std::uint32_t surfaceWidth = 1920;
  std::uint32_t surfaceHeight = 1080;
  int frames = 8;
  const char* shaderDir = nullptr;
  dg::video::PixelFormat format = dg::video::PixelFormat::Yuv420p;
  double movieFps = 24.0;
  std::uint32_t movieFrames = 48;

  for (int i = 1; i < argc; ++i) {
    if (std::strcmp(argv[i], "--width") == 0 && i + 1 < argc) {
      surfaceWidth =
          static_cast<std::uint32_t>(std::strtoul(argv[++i], nullptr, 10));
    } else if (std::strcmp(argv[i], "--height") == 0 && i + 1 < argc) {
      surfaceHeight =
          static_cast<std::uint32_t>(std::strtoul(argv[++i], nullptr, 10));
    } else if (std::strcmp(argv[i], "--frames") == 0 && i + 1 < argc) {
      frames = static_cast<int>(std::strtol(argv[++i], nullptr, 10));
    } else if (std::strcmp(argv[i], "--shader-dir") == 0 && i + 1 < argc) {
      shaderDir = argv[++i];
    } else if (std::strcmp(argv[i], "--format") == 0 && i + 1 < argc) {
      if (!parseFormat(argv[++i], &format)) {
        std::printf(
            "error: --format must be yuv420p, nv12 or rgba8\n");
        return 1;
      }
    } else if (std::strcmp(argv[i], "--movie-fps") == 0 && i + 1 < argc) {
      movieFps = std::strtod(argv[++i], nullptr);
    } else if (std::strcmp(argv[i], "--movie-frames") == 0 && i + 1 < argc) {
      movieFrames =
          static_cast<std::uint32_t>(std::strtoul(argv[++i], nullptr, 10));
    } else {
      std::printf(
          "usage: dg_ps4_video_smoke [--width W] [--height H] [--frames N] "
          "[--shader-dir DIR] [--format yuv420p|nv12|rgba8] "
          "[--movie-fps FPS] [--movie-frames N]\n");
      return 1;
    }
  }
  if (frames <= 0) {
    std::printf("error: --frames must be positive\n");
    return 1;
  }
  if (movieFrames == 0) {
    std::printf("error: --movie-frames must be positive\n");
    return 1;
  }
  if (!(movieFps > 0.0) || !std::isfinite(movieFps) || movieFps > 240.0) {
    std::printf("error: --movie-fps must be finite and in (0, 240]\n");
    return 1;
  }
  if (shaderDir != nullptr && !set_shader_dir_env(shaderDir)) {
    std::printf("error: failed to set DG_PS4_SHADER_DIR\n");
    return 1;
  }

  dg::render::RendererConfig rendererConfig;
  rendererConfig.backend = dg::render::BackendKind::Ps4Gcm;
  rendererConfig.width = surfaceWidth;
  rendererConfig.height = surfaceHeight;
  rendererConfig.msaa_samples = 1;
  rendererConfig.vsync = true;
  rendererConfig.title = "Drunken Goddess Reflux video smoke";

  Renderer renderer;
  std::string error;
  if (!renderer.initialize(rendererConfig, &error)) {
    std::printf("video: Renderer::initialize(Ps4Gcm %ux%u) failed: %s\n",
                surfaceWidth, surfaceHeight, error.c_str());
    std::printf("video: RESULT FAIL reason=renderer-init\n");
    return 2;
  }
  std::printf(
      "video: backend=%s %ux%u frames=%d format=%s movie=%ux%u "
      "fps=%.3f movie_frames=%u\n",
      renderer.backendName(), surfaceWidth, surfaceHeight, frames,
      dg::video::pixelFormatName(format), kMovieWidth, kMovieHeight, movieFps,
      movieFrames);

  bool statsOk = false;
  {
    Ps4VideoPresenterConfig presenterConfig;
    presenterConfig.movieFilter = FilterMode::Linear;
    presenterConfig.drawMovie = true;
    presenterConfig.clearColor = Color::black();

    Ps4VideoPresenter presenter(renderer, presenterConfig);
    dg::video::VideoInfo info;
    info.width = kMovieWidth;
    info.height = kMovieHeight;
    info.fps = movieFps;
    info.frameCount = movieFrames;
    info.format = format;
    if (!presenter.configureVideo(info, &error)) {
      std::printf("video: configureVideo failed: %s\n", error.c_str());
      std::printf("video: RESULT FAIL reason=configure-video\n");
      return 3;
    }

    PipelineDesc overlayDesc;
    overlayDesc.topology = dg::render::PrimitiveTopology::TriangleList;
    overlayDesc.blend = dg::render::BlendMode::Alpha;
    overlayDesc.filter = FilterMode::Nearest;
    overlayDesc.wrap = dg::render::WrapMode::Clamp;
    const PipelineId overlayPipeline =
        renderer.createPipeline(overlayDesc, &error);
    if (overlayPipeline == dg::render::kInvalidPipeline) {
      std::printf("video: overlay createPipeline failed: %s\n",
                  error.c_str());
      std::printf("video: RESULT FAIL reason=overlay-pipeline\n");
      return 3;
    }

    int overlayDraws = 0;
    int overlayCalls = 0;
    bool frameOk = true;
    bool stepOk = true;
    for (int frame = 0; frame < frames; ++frame) {
      const std::uint32_t movieFrame =
          static_cast<std::uint32_t>(frame) % movieFrames;
      const double mediaTime = static_cast<double>(movieFrame) / movieFps;
      SyntheticFrame synthetic;
      buildSyntheticFrame(format, movieFrame, kMovieWidth, kMovieHeight,
                          &synthetic);
      const dg::video::VideoFrameView view = synthetic.view(movieFrame, mediaTime);
      std::string uploadError;
      if (!presenter.upload(view, &uploadError)) {
        std::printf("video: upload(%u) failed: %s\n", movieFrame,
                    uploadError.c_str());
        std::printf("video: RESULT FAIL reason=upload frame=%u\n", movieFrame);
        return 3;
      }

      Ps4VideoPresenterRequest request;
      request.deltaSeconds = 1.0 / 60.0;
      request.playing = true;
      request.opacity = 1.0;
      request.hasMediaTime = true;
      request.mediaTimeSeconds = mediaTime;
      if (movieFrame == 0 && frame > 0) {
        request.loopsCrossed = 1;
      }
      const dg::render::ps4::Ps4VideoOverlayCallback overlay =
          [&](Renderer& r, const Ps4VideoPresentContext& context,
              std::string* overlayError) -> bool {
        ++overlayCalls;
        const float barHeight =
            std::max(1.0f, static_cast<float>(context.surfaceHeight) * 0.1f);
        Rect bar;
        bar.x = 0.0f;
        bar.y = static_cast<float>(context.surfaceHeight) - barHeight;
        bar.width = static_cast<float>(context.surfaceWidth);
        bar.height = barHeight;
        if (!r.drawRect(overlayPipeline, dg::render::kInvalidTexture, bar,
                        Color(16, 16, 24, 128), UvRect::full(),
                        overlayError)) {
          return false;
        }
        ++overlayDraws;
        const float marker = std::max(
            4.0f, static_cast<float>(
                      std::min(context.surfaceWidth, context.surfaceHeight)) /
                      16.0f);
        const std::uint32_t index =
            context.frameIndex == dg::render::ps4::kNoVideoFrame
                ? 0u
                : context.frameIndex;
        const float travel = static_cast<float>(context.surfaceWidth) - marker;
        Rect quad;
        quad.x = std::fmod(static_cast<float>(index) * marker * 2.0f,
                           std::max(1.0f, travel));
        quad.y = marker * 0.5f;
        quad.width = marker;
        quad.height = marker;
        if (!r.drawRect(overlayPipeline, dg::render::kInvalidTexture, quad,
                        Color(255, 255, 255, 220), UvRect::full(),
                        overlayError)) {
          return false;
        }
        ++overlayDraws;
        return true;
      };

      std::string presentError;
      if (!presenter.present(request, overlay, &presentError)) {
        std::printf("video: present(%d) failed: %s\n", frame,
                    presentError.c_str());
        std::printf("video: RESULT FAIL reason=present frame=%d\n", frame);
        return 3;
      }
      const Ps4VideoPresentContext& ctx = presenter.lastContext();
      const bool frameVisible = ctx.configured && ctx.hasVideo &&
                                ctx.movieVisible && ctx.frameIndex == movieFrame;
      const bool pacerMatched =
          ctx.newFrame && ctx.pacerFrameIndex == movieFrame;
      if (!frameVisible || !pacerMatched) {
        frameOk = false;
        stepOk = stepOk && pacerMatched;
      }
      std::printf(
          "video: frame %d presented (frame_index=%u pacer_frame=%u "
          "overlay_draws=%d movie_visible=%d new_frame=%d)\n",
          frame, ctx.frameIndex, ctx.pacerFrameIndex, overlayDraws,
          ctx.movieVisible ? 1 : 0, ctx.newFrame ? 1 : 0);
    }

    const dg::render::RenderStats renderStats = renderer.stats();
    const auto& stats = presenter.stats();
    const auto& pacerStats = presenter.pacer().stats();
    const std::int64_t expectedOverlayDraws =
        static_cast<std::int64_t>(frames) * 2;
    statsOk =
        frameOk && stepOk && overlayCalls == frames &&
        overlayDraws == expectedOverlayDraws &&
        stats.uploads == static_cast<std::uint64_t>(frames) &&
        stats.uploadFailures == 0 && stats.textureCreates == 1 &&
        stats.textureUpdates == static_cast<std::uint64_t>(std::max(0, frames - 1)) &&
        stats.presents == static_cast<std::uint64_t>(frames) &&
        stats.presentFailures == 0 && stats.beginFailures == 0 &&
        stats.endFailures == 0 &&
        stats.movieDraws == static_cast<std::uint64_t>(frames) &&
        stats.movieSkips == 0 && stats.movieDrawFailures == 0 &&
        stats.overlayCalls == static_cast<std::uint64_t>(frames) &&
        stats.overlayDrawCalls ==
            static_cast<std::uint64_t>(expectedOverlayDraws) &&
        stats.overlayRejects == 0 &&
        stats.explicitTimeTicks == static_cast<std::uint64_t>(frames) &&
        stats.audioClockTicks == 0 && stats.wallTimeTicks == 0 &&
        stats.newFrameTicks == static_cast<std::uint64_t>(frames) &&
        stats.pacingMismatches == 0 && stats.droppedFrames == 0 &&
        pacerStats.ticks == static_cast<std::uint64_t>(frames) &&
        renderStats.frame_index == static_cast<std::uint64_t>(frames) &&
        renderStats.draw_calls ==
            static_cast<std::uint64_t>(frames * 3) &&
        renderStats.rejected_commands == 0 && !renderStats.in_frame;
    if (format != dg::video::PixelFormat::Rgba8) {
      statsOk = statsOk && stats.yuvUploads == static_cast<std::uint64_t>(frames) &&
                stats.rgbaUploads == 0;
    } else {
      statsOk = statsOk && stats.rgbaUploads == static_cast<std::uint64_t>(frames) &&
                stats.yuvUploads == 0;
    }

    std::string report = presenter.makeReport();
    std::printf("%s", report.c_str());
    if (!presenter.lastError().empty()) {
      std::printf("video: last_error=%s\n",
                  presenter.lastError().c_str());
    }
    std::printf(
        "video: stats%s (presents=%llu movie_draws=%llu "
        "overlay_calls=%llu overlay_draw_calls=%llu frame_index=%llu "
        "rejected=%llu)\n",
        statsOk ? " ok" : " FAILED",
        static_cast<unsigned long long>(stats.presents),
        static_cast<unsigned long long>(stats.movieDraws),
        static_cast<unsigned long long>(stats.overlayCalls),
        static_cast<unsigned long long>(stats.overlayDrawCalls),
        static_cast<unsigned long long>(renderStats.frame_index),
        static_cast<unsigned long long>(renderStats.rejected_commands));

    std::string destroyError;
    if (!renderer.destroyPipeline(overlayPipeline, &destroyError)) {
      std::printf("video: destroy overlay pipeline failed: %s\n",
                  destroyError.c_str());
      statsOk = false;
    }
  }

  renderer.shutdown();
  if (!statsOk) {
    std::printf("video: RESULT FAIL\n");
    return 3;
  }
  std::printf("video: RESULT PASS\n");
  return 0;
}
