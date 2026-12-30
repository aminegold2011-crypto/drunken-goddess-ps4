// PS4 unified video presenter smoke driver (tasks s10 + p25).
//
// Drives dg::render::Renderer with BackendKind::Ps4Gcm (or Software on a host
// build with --backend software) through
// dg::render::ps4::Ps4VideoPresenter for a number of display ticks:
//
//   Synthetic mode (default, no --movie): generates color-bar frames in
//   YUV420p (default), NV12 or RGBA8 with a moving white band, uploads them
//   through the presenter's VideoFrameUploader contract, and presents the
//   aspect-fit movie with the explicit-timeline Ps4FramePacer + software UI
//   overlay callback.
//
//   Real-movie mode (--movie PATH): wires the real software decode hook
//   (createPs4VideoDecodeHook -> OpenH264 subset + in-tree MP4 demuxer,
//   p25) through dg::video::VideoPlayer into the same Ps4VideoPresenter:
//     * hook output format follows --format (yuv420p/nv12/rgba8);
//     * if the MP4 has an AAC track and --no-audio-clock is not given, a
//       PS4 AudioOut master clock (Ps4AudioOutClock) drives both VideoPlayer
//       and Ps4VideoPresenter; the host smoke advances it with simulated
//       48 kHz/256-frame sceAudioOut grains (800 frames = 1/60 s per tick)
//       until the real device thread (p26) replaces the grain source;
//     * video-only movies (movie_51) or --no-audio-clock use the wall clock
//       in VideoPlayer and explicit clip-local media time in the presenter;
//     * --loop (default) loops forever, --no-loop ends at the last frame;
//     * --seek-tick N --seek-seconds S performs a real seek at tick N;
//     * --pause-tick N --pause-ticks M pauses player + audio clock for M
//       display ticks (the presenter holds the frame, paused=true).
//
// Intended to run on a PS4 console (OpenOrbis + OpenGNM + PSBC shader
// binaries) once the package contains:
//   /app0/assets/shaders/clear.frag.sb
//   /app0/assets/shaders/dg_2d.vert.sb
//   /app0/assets/shaders/dg_2d.frag.sb
//
// On a host build BackendKind::Ps4Gcm resolves to the nullptr hook and the
// program prints the hook error and exits 2; pass --backend software to run
// the host smoke (dg_ps4_video_smoke_host).
//
// Exit codes: 0 success, 1 usage error, 2 renderer init failure,
// 3 configure/decode/upload/present/stats verification failure.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <string>
#include <utility>
#include <vector>

#include "render/backend.h"
#include "render/ps4/ps4_video_presenter.h"
#include "render/renderer.h"
#include "video/mp4_demuxer.h"
#include "video/ps4_audio_clock.h"
#include "video/ps4_decode_hook.h"
#include "video/video_player.h"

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

// Display tick used by the smoke loop (60 Hz, matching the GNM flip cadence
// and Ps4FramePacer expectations).
constexpr double kDisplayDeltaSeconds = 1.0 / 60.0;
// AudioOut grain cadence for the host audio-clock simulation: 48 kHz / 60 Hz =
// 800 frames per tick, submitted as 3 x 256 + 32 frame grains.
constexpr std::uint32_t kAudioGrainFrames = 256;
constexpr std::uint32_t kAudioFramesPerTick = 800;
constexpr std::uint32_t kAudioSampleRate = 48000;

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

struct SmokeOptions {
  std::uint32_t surfaceWidth = 1920;
  std::uint32_t surfaceHeight = 1080;
  int frames = 8;
  const char* shaderDir = nullptr;
  dg::video::PixelFormat format = dg::video::PixelFormat::Yuv420p;
  double movieFps = 24.0;
  std::uint32_t movieFrames = 48;
  std::string moviePath;
  bool backendSoftware = false;
  bool loop = true;
  bool noAudioClock = false;
  int seekTick = -1;
  double seekSeconds = 0.0;
  int pauseTick = -1;
  int pauseTicks = 0;
};

void printUsage() {
  std::printf(
      "usage: dg_ps4_video_smoke [--width W] [--height H] [--frames N] "
      "[--shader-dir DIR] [--format yuv420p|nv12|rgba8] "
      "[--movie-fps FPS] [--movie-frames N] [--backend ps4gcm|software] "
      "[--movie PATH] [--loop|--no-loop] [--no-audio-clock] "
      "[--seek-tick N --seek-seconds S] [--pause-tick N --pause-ticks M]\n");
}

// Real-movie smoke: decode the prepared MP4 with the compiled software decode
// hook, run it through dg::video::VideoPlayer and Ps4VideoPresenter, and
// verify frame-exact upload/pacer agreement plus A/V sync bookkeeping.
int runMovieSmoke(Renderer& renderer, const SmokeOptions& opts) {
  dg::video::Mp4Demuxer probe;
  std::string error;
  if (!probe.openFile(opts.moviePath, &error)) {
    std::printf("video: movie probe failed: %s\n", error.c_str());
    return 3;
  }
  const bool hasAudio = probe.audio().present && probe.audio().sampleCount > 0;
  probe.close();

  const bool useAudioClock = hasAudio && !opts.noAudioClock;
  dg::video::Ps4AudioOutClockConfig clockConfig;
  clockConfig.sampleRate = kAudioSampleRate;
  clockConfig.nominalGrainFrames = kAudioGrainFrames;
  dg::video::Ps4AudioOutClock clock(clockConfig);
  if (useAudioClock) {
    if (!clock.configure(clockConfig, &error) || !clock.anchor(0.0)) {
      std::printf("video: audio clock setup failed: %s\n",
                  error.empty() ? "anchor failed" : error.c_str());
      return 3;
    }
    clock.setPlaying(true);
  }

  Ps4VideoPresenterConfig presenterConfig;
  presenterConfig.movieFilter = FilterMode::Linear;
  presenterConfig.drawMovie = true;
  presenterConfig.clearColor = Color::black();
  Ps4VideoPresenter presenter(renderer, presenterConfig);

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
    return 3;
  }

  dg::video::Ps4DecoderConfig decoderConfig;
  decoderConfig.outputFormat = opts.format;
  std::unique_ptr<dg::video::Ps4VideoDecodeHook> decodeHook =
      dg::video::createPs4VideoDecodeHook();
  if (!decodeHook) {
    const dg::video::Ps4VideoBackendAvailability availability =
        dg::video::queryPs4VideoBackendAvailability();
    std::printf(
        "video: no software video decoder compiled in this build (%s; "
        "%s)\n",
        availability.softwareDetail.c_str(),
        availability.softwareOpenH264Detail.c_str());
    return 3;
  }
  auto source = dg::video::createPs4VideoDecodeSource(
      std::move(decodeHook), decoderConfig);
  dg::video::PlaybackOptions playback;
  playback.loopCount = opts.loop ? -1 : 0;
  playback.playbackRate = 1.0;
  playback.autoplay = false;

  dg::video::VideoPlayer player;
  if (!player.open(std::move(source), opts.moviePath, playback, &presenter,
                   useAudioClock ? &clock : nullptr, &error)) {
    std::printf("video: movie open failed: %s\n", error.c_str());
    std::printf("video: RESULT FAIL reason=movie-open\n");
    return 3;
  }
  if (!presenter.configureVideo(player.info(), &error)) {
    std::printf("video: configureVideo failed: %s\n", error.c_str());
    std::printf("video: RESULT FAIL reason=configure-video\n");
    return 3;
  }
  const dg::video::VideoInfo info = player.info();
  player.play();

  int overlayDraws = 0;
  int overlayCalls = 0;
  bool frameOk = true;
  std::uint64_t pausedTicks = 0;
  std::uint64_t pausedContextTicks = 0;
  std::uint64_t endedHoldTicks = 0;
  std::uint64_t audioDrivenTicks = 0;
  std::uint64_t wallDrivenTicks = 0;
  std::uint64_t noneTicks = 0;
  std::uint64_t audioGrainTicks = 0;
  const auto inPauseWindow = [&](int tick) {
    return opts.pauseTicks > 0 && opts.pauseTick >= 0 &&
           tick >= opts.pauseTick && tick < opts.pauseTick + opts.pauseTicks;
  };

  for (int tick = 0; tick < opts.frames; ++tick) {
    const bool pausedNow = inPauseWindow(tick);
    const bool pausedBefore = tick > 0 && inPauseWindow(tick - 1);
    if (pausedNow && !pausedBefore) {
      player.pause();
      if (useAudioClock) {
        clock.setPlaying(false);
      }
    } else if (!pausedNow && pausedBefore) {
      player.play();
      if (useAudioClock) {
        clock.setPlaying(true);
      }
    }
    if (pausedNow) {
      ++pausedTicks;
    }
    const bool stateEndedBeforeUpdate =
        player.state() == dg::video::PlaybackState::Ended;
    if (stateEndedBeforeUpdate) {
      ++endedHoldTicks;
    }

    const bool seekNow = opts.seekTick >= 0 && tick == opts.seekTick;
    if (seekNow && !player.seek(opts.seekSeconds)) {
      std::printf("video: movie seek(%d -> %.6f) failed: %s\n", tick,
                  opts.seekSeconds, player.lastError().c_str());
      return 3;
    }

    if (useAudioClock && !pausedNow && !stateEndedBeforeUpdate) {
      // Simulated sceAudioOut grain cadence: 3 x 256 + 32 = 800 frames at
      // 48 kHz, i.e. exactly one 60 Hz display tick of audio timeline.
      std::uint32_t remaining = kAudioFramesPerTick;
      const std::uint32_t grain = clock.config().nominalGrainFrames;
      while (remaining > 0) {
        const std::uint32_t chunk = std::min(grain, remaining);
        clock.submitGrain(chunk, chunk);
        remaining -= chunk;
      }
      ++audioGrainTicks;
    }

    const dg::video::UpdateResult update = player.update(kDisplayDeltaSeconds);
    if (update.uploadFailed) {
      std::printf("video: movie update(%d) failed: %s\n", tick,
                  player.lastError().c_str());
      return 3;
    }
    if (update.clockSource == dg::video::ClockSource::Audio) {
      ++audioDrivenTicks;
    } else if (update.clockSource == dg::video::ClockSource::Wall) {
      ++wallDrivenTicks;
    } else {
      ++noneTicks;
    }

    Ps4VideoPresenterRequest request;
    request.deltaSeconds = kDisplayDeltaSeconds;
    request.playing = player.isPlaying();
    request.ended = player.state() == dg::video::PlaybackState::Ended;
    request.opacity = 1.0;
    request.audioClock = useAudioClock ? &clock : nullptr;
    request.hasMediaTime = true;
    request.mediaTimeSeconds = update.mediaTimeSeconds;
    request.loopsCrossed = update.loopsCrossed;
    if (seekNow) {
      request.seekRequested = true;
      request.seekSeconds = update.mediaTimeSeconds;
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
                      Color(16, 16, 24, 128), UvRect::full(), overlayError)) {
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
                      Color(255, 255, 255, 220), UvRect::full(), overlayError)) {
        return false;
      }
      ++overlayDraws;
      return true;
    };

    std::string presentError;
    if (!presenter.present(request, overlay, &presentError)) {
      std::printf("video: movie present(%d) failed: %s\n", tick,
                  presentError.c_str());
      return 3;
    }
    const Ps4VideoPresentContext& ctx = presenter.lastContext();
    if (ctx.paused) {
      ++pausedContextTicks;
    }
    const std::uint32_t uploaded = presenter.lastUploadedFrameIndex();
    const bool pacerTick = ctx.newFrame || ctx.repeated || ctx.ended;
    const bool tickOk = presenter.hasFrame() && ctx.configured &&
                        ctx.hasVideo && ctx.movieVisible &&
                        uploaded == update.frameIndex &&
                        ctx.frameIndex == uploaded &&
                        (!pacerTick || ctx.pacerFrameIndex == uploaded);
    if (!tickOk) {
      frameOk = false;
      std::printf(
          "video: movie tick %d frame mismatch "
          "(uploaded=%u update=%u ctx=%u pacer=%u new=%d rep=%d end=%d)\n",
          tick, uploaded, update.frameIndex, ctx.frameIndex,
          ctx.pacerFrameIndex, ctx.newFrame ? 1 : 0, ctx.repeated ? 1 : 0,
          ctx.ended ? 1 : 0);
    }
    std::printf(
        "video: frame %d presented (frame_index=%u pacer_frame=%u "
        "media_time=%.4f lap=%lld new_frame=%d repeated=%d paused=%d ended=%d "
        "clock=%s overlay_draws=%d movie_visible=%d)\n",
        tick, ctx.frameIndex, ctx.pacerFrameIndex, ctx.mediaTimeSeconds,
        static_cast<long long>(ctx.lap), ctx.newFrame ? 1 : 0,
        ctx.repeated ? 1 : 0, ctx.paused ? 1 : 0, ctx.ended ? 1 : 0,
        dg::video::clockSourceName(update.clockSource), overlayDraws,
        ctx.movieVisible ? 1 : 0);
  }

  const dg::render::RenderStats renderStats = renderer.stats();
  const auto& stats = presenter.stats();
  const auto& pacerStats = presenter.pacer().stats();
  const auto& playerStats = player.stats();
  const auto& clockStats = clock.stats();
  const std::int64_t expectedOverlayDraws =
      static_cast<std::int64_t>(opts.frames) * 2;
  const std::uint64_t expectedPacedTicks =
      static_cast<std::uint64_t>(opts.frames) - pausedTicks - endedHoldTicks;

  bool statsOk =
      frameOk && overlayCalls == opts.frames &&
      overlayDraws == expectedOverlayDraws &&
      stats.uploads == playerStats.framesPresented &&
      stats.uploadFailures == 0 && stats.textureCreates == 1 &&
      stats.textureUpdates ==
          static_cast<std::uint64_t>(std::max<std::int64_t>(
              0, static_cast<std::int64_t>(stats.uploads) - 1)) &&
      stats.presents == static_cast<std::uint64_t>(opts.frames) &&
      stats.presentFailures == 0 && stats.beginFailures == 0 &&
      stats.endFailures == 0 &&
      stats.movieDraws == static_cast<std::uint64_t>(opts.frames) &&
      stats.movieSkips == 0 && stats.movieDrawFailures == 0 &&
      stats.overlayCalls == static_cast<std::uint64_t>(opts.frames) &&
      stats.overlayDrawCalls ==
          static_cast<std::uint64_t>(expectedOverlayDraws) &&
      stats.overlayRejects == 0 &&
      // A tick that carries request.seekRequested uses the presenter's forced
      // clip-local seek timeline and is tallied in stats.seekResets rather
      // than in one of the three steady-state time-source counters.
      stats.audioClockTicks + stats.explicitTimeTicks +
              (opts.seekTick >= 0 ? 1u : 0u) ==
          static_cast<std::uint64_t>(opts.frames) &&
      stats.wallTimeTicks == 0 && stats.pacingMismatches == 0 &&
      stats.droppedFrames == 0 && pacerStats.ticks ==
          static_cast<std::uint64_t>(opts.frames) &&
      renderStats.frame_index == static_cast<std::uint64_t>(opts.frames) &&
      renderStats.draw_calls ==
          static_cast<std::uint64_t>(opts.frames) * 3u &&
      renderStats.rejected_commands == 0 && !renderStats.in_frame &&
      playerStats.decodeFailures == 0 && playerStats.uploadFailures == 0 &&
      playerStats.framesPresented >= 1 &&
      playerStats.audioStallFallbacks == 0 &&
      playerStats.audioFallbackUpdates == 0 &&
      pausedContextTicks == pausedTicks &&
      audioDrivenTicks + wallDrivenTicks + noneTicks ==
          static_cast<std::uint64_t>(opts.frames) &&
      playerStats.audioDrivenUpdates == audioDrivenTicks &&
      playerStats.wallDrivenUpdates == wallDrivenTicks &&
      noneTicks == pausedTicks + endedHoldTicks;
  if (opts.format != dg::video::PixelFormat::Rgba8) {
    statsOk = statsOk && stats.yuvUploads == stats.uploads &&
              stats.rgbaUploads == 0;
  } else {
    statsOk = statsOk && stats.rgbaUploads == stats.uploads &&
              stats.yuvUploads == 0;
  }
  if (useAudioClock) {
    statsOk =
        statsOk && wallDrivenTicks == 0 &&
        audioDrivenTicks == expectedPacedTicks &&
        clockStats.grainsSubmitted == audioGrainTicks * 4u &&
        clockStats.framesOutput == audioGrainTicks * kAudioFramesPerTick &&
        clockStats.contentFrames == clockStats.framesOutput &&
        clockStats.underrunGrains == 0 && clockStats.silenceFrames == 0 &&
        // VideoPlayer::open() calls resetEpoch(0, notifyAudio=true), which
        // resets the anchored audio clock once; an explicit seek adds one.
        clockStats.seeks == (opts.seekTick >= 0 ? 2u : 1u);
  } else {
    statsOk = statsOk && audioDrivenTicks == 0 &&
              wallDrivenTicks == expectedPacedTicks &&
              clockStats.grainsSubmitted == 0;
  }
  if (opts.seekTick >= 0) {
    statsOk = statsOk && playerStats.seeks == 1 && stats.seekResets == 1;
  } else {
    statsOk = statsOk && playerStats.seeks == 0 && stats.seekResets == 0;
  }
  if (opts.loop && opts.seekTick < 0 && opts.pauseTicks == 0) {
    const double playingSeconds =
        static_cast<double>(opts.frames) * kDisplayDeltaSeconds;
    if (playingSeconds > info.durationSeconds() + 2.0 / 60.0) {
      statsOk = statsOk && playerStats.loops >= 1 && stats.loopResets >= 1;
    }
  }
  std::printf(
      "video: movie path=%s decode=%s size=%ux%u fps=%.4f "
      "movie_frames=%u duration=%.6f format=%s ticks=%d uploads=%llu "
      "frames_presented=%llu loops=%llu seeks=%llu audio_track=%d "
      "audio_clock=%s audio_clock_media_time=%.6f audio_clock_ticks=%llu "
      "explicit_ticks=%llu audio_driven_ticks=%llu wall_driven_ticks=%llu "
      "paused_ticks=%llu ended_ticks=%llu max_audio_drift=%.6f "
      "grains_submitted=%llu\n",
      opts.moviePath.c_str(), player.backendName(), info.width, info.height,
      info.fps, info.frameCount, info.durationSeconds(),
      dg::video::pixelFormatName(opts.format), opts.frames,
      static_cast<unsigned long long>(stats.uploads),
      static_cast<unsigned long long>(playerStats.framesPresented),
      static_cast<unsigned long long>(playerStats.loops),
      static_cast<unsigned long long>(playerStats.seeks), hasAudio ? 1 : 0,
      useAudioClock ? "ps4-audioout-clock-simulated-48k-grains" : "off",
      clock.mediaTimeSeconds(),
      static_cast<unsigned long long>(stats.audioClockTicks),
      static_cast<unsigned long long>(stats.explicitTimeTicks),
      static_cast<unsigned long long>(audioDrivenTicks),
      static_cast<unsigned long long>(wallDrivenTicks),
      static_cast<unsigned long long>(pausedTicks),
      static_cast<unsigned long long>(pacerStats.endedTicks),
      playerStats.maxAudioDriftSeconds,
      static_cast<unsigned long long>(clockStats.grainsSubmitted));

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
  bool pipelineOk =
      renderer.destroyPipeline(overlayPipeline, &destroyError);
  if (!pipelineOk) {
    std::printf("video: destroy overlay pipeline failed: %s\n",
                destroyError.c_str());
  }
  return statsOk && pipelineOk ? 0 : 3;
}

}  // namespace

int main(int argc, char** argv) {
  SmokeOptions opts;
  for (int i = 1; i < argc; ++i) {
    if (std::strcmp(argv[i], "--width") == 0 && i + 1 < argc) {
      opts.surfaceWidth =
          static_cast<std::uint32_t>(std::strtoul(argv[++i], nullptr, 10));
    } else if (std::strcmp(argv[i], "--height") == 0 && i + 1 < argc) {
      opts.surfaceHeight =
          static_cast<std::uint32_t>(std::strtoul(argv[++i], nullptr, 10));
    } else if (std::strcmp(argv[i], "--frames") == 0 && i + 1 < argc) {
      opts.frames = static_cast<int>(std::strtol(argv[++i], nullptr, 10));
    } else if (std::strcmp(argv[i], "--shader-dir") == 0 && i + 1 < argc) {
      opts.shaderDir = argv[++i];
    } else if (std::strcmp(argv[i], "--format") == 0 && i + 1 < argc) {
      if (!parseFormat(argv[++i], &opts.format)) {
        std::printf(
            "error: --format must be yuv420p, nv12 or rgba8\n");
        return 1;
      }
    } else if (std::strcmp(argv[i], "--movie-fps") == 0 && i + 1 < argc) {
      opts.movieFps = std::strtod(argv[++i], nullptr);
    } else if (std::strcmp(argv[i], "--movie-frames") == 0 && i + 1 < argc) {
      opts.movieFrames =
          static_cast<std::uint32_t>(std::strtoul(argv[++i], nullptr, 10));
    } else if (std::strcmp(argv[i], "--movie") == 0 && i + 1 < argc) {
      opts.moviePath = argv[++i];
    } else if (std::strcmp(argv[i], "--backend") == 0 && i + 1 < argc) {
      const char* backend = argv[++i];
      if (std::strcmp(backend, "ps4gcm") == 0) {
        opts.backendSoftware = false;
      } else if (std::strcmp(backend, "software") == 0) {
        opts.backendSoftware = true;
      } else {
        std::printf("error: --backend must be ps4gcm or software\n");
        return 1;
      }
    } else if (std::strcmp(argv[i], "--loop") == 0) {
      opts.loop = true;
    } else if (std::strcmp(argv[i], "--no-loop") == 0) {
      opts.loop = false;
    } else if (std::strcmp(argv[i], "--no-audio-clock") == 0) {
      opts.noAudioClock = true;
    } else if (std::strcmp(argv[i], "--seek-tick") == 0 && i + 1 < argc) {
      opts.seekTick =
          static_cast<int>(std::strtol(argv[++i], nullptr, 10));
    } else if (std::strcmp(argv[i], "--seek-seconds") == 0 && i + 1 < argc) {
      opts.seekSeconds = std::strtod(argv[++i], nullptr);
    } else if (std::strcmp(argv[i], "--pause-tick") == 0 && i + 1 < argc) {
      opts.pauseTick =
          static_cast<int>(std::strtol(argv[++i], nullptr, 10));
    } else if (std::strcmp(argv[i], "--pause-ticks") == 0 && i + 1 < argc) {
      opts.pauseTicks =
          static_cast<int>(std::strtol(argv[++i], nullptr, 10));
    } else if (std::strcmp(argv[i], "--help") == 0 ||
               std::strcmp(argv[i], "-h") == 0) {
      printUsage();
      return 0;
    } else {
      printUsage();
      return 1;
    }
  }
  if (opts.frames <= 0) {
    std::printf("error: --frames must be positive\n");
    return 1;
  }
  if (opts.movieFrames == 0) {
    std::printf("error: --movie-frames must be positive\n");
    return 1;
  }
  if (!(opts.movieFps > 0.0) || !std::isfinite(opts.movieFps) ||
      opts.movieFps > 240.0) {
    std::printf("error: --movie-fps must be finite and in (0, 240]\n");
    return 1;
  }
  if (opts.seekTick >= 0) {
    if (opts.seekTick >= opts.frames) {
      std::printf("error: --seek-tick must be < --frames\n");
      return 1;
    }
    if (!std::isfinite(opts.seekSeconds) || opts.seekSeconds < 0.0) {
      std::printf("error: --seek-seconds must be finite and >= 0\n");
      return 1;
    }
  } else if (opts.seekSeconds != 0.0) {
    std::printf("error: --seek-seconds requires --seek-tick\n");
    return 1;
  }
  if (opts.pauseTicks < 0) {
    std::printf("error: --pause-ticks must be >= 0\n");
    return 1;
  }
  if (opts.pauseTicks > 0 && (opts.pauseTick < 0 ||
                              opts.pauseTick >= opts.frames)) {
    std::printf("error: --pause-tick must be in [0, --frames) when "
                "--pause-ticks > 0\n");
    return 1;
  }
  if (opts.shaderDir != nullptr && !set_shader_dir_env(opts.shaderDir)) {
    std::printf("error: failed to set DG_PS4_SHADER_DIR\n");
    return 1;
  }

  dg::render::RendererConfig rendererConfig;
  rendererConfig.backend = opts.backendSoftware
                               ? dg::render::BackendKind::Software
                               : dg::render::BackendKind::Ps4Gcm;
  rendererConfig.width = opts.surfaceWidth;
  rendererConfig.height = opts.surfaceHeight;
  rendererConfig.msaa_samples = 1;
  rendererConfig.vsync = true;
  rendererConfig.title = "Drunken Goddess Reflux video smoke";

  Renderer renderer;
  std::string error;
  if (!renderer.initialize(rendererConfig, &error)) {
    std::printf("video: Renderer::initialize(%s %ux%u) failed: %s\n",
                opts.backendSoftware ? "Software" : "Ps4Gcm",
                opts.surfaceWidth, opts.surfaceHeight, error.c_str());
    std::printf("video: RESULT FAIL reason=renderer-init\n");
    return 2;
  }

  int result = 0;
  if (!opts.moviePath.empty()) {
    std::printf(
        "video: backend=%s %ux%u ticks=%d format=%s mode=movie "
        "movie=%s\n",
        renderer.backendName(), opts.surfaceWidth, opts.surfaceHeight,
        opts.frames, dg::video::pixelFormatName(opts.format),
        opts.moviePath.c_str());
    result = runMovieSmoke(renderer, opts);
  } else {
    std::printf(
        "video: backend=%s %ux%u frames=%d format=%s movie=%ux%u "
        "fps=%.3f movie_frames=%u\n",
        renderer.backendName(), opts.surfaceWidth, opts.surfaceHeight,
        opts.frames, dg::video::pixelFormatName(opts.format), kMovieWidth,
        kMovieHeight, opts.movieFps, opts.movieFrames);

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
      info.fps = opts.movieFps;
      info.frameCount = opts.movieFrames;
      info.format = opts.format;
      if (!presenter.configureVideo(info, &error)) {
        std::printf("video: configureVideo failed: %s\n", error.c_str());
        std::printf("video: RESULT FAIL reason=configure-video\n");
        renderer.shutdown();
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
        renderer.shutdown();
        return 3;
      }

      int overlayDraws = 0;
      int overlayCalls = 0;
      bool frameOk = true;
      bool stepOk = true;
      for (int frame = 0; frame < opts.frames; ++frame) {
        const std::uint32_t movieFrame =
            static_cast<std::uint32_t>(frame) % opts.movieFrames;
        const double mediaTime = static_cast<double>(movieFrame) / opts.movieFps;
        SyntheticFrame synthetic;
        buildSyntheticFrame(opts.format, movieFrame, kMovieWidth, kMovieHeight,
                            &synthetic);
        const dg::video::VideoFrameView view =
            synthetic.view(movieFrame, mediaTime);
        std::string uploadError;
        if (!presenter.upload(view, &uploadError)) {
          std::printf("video: upload(%u) failed: %s\n", movieFrame,
                      uploadError.c_str());
          std::printf("video: RESULT FAIL reason=upload frame=%u\n", movieFrame);
          renderer.shutdown();
          return 3;
        }

        Ps4VideoPresenterRequest request;
        request.deltaSeconds = kDisplayDeltaSeconds;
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
          const float travel =
              static_cast<float>(context.surfaceWidth) - marker;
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
          renderer.shutdown();
          return 3;
        }
        const Ps4VideoPresentContext& ctx = presenter.lastContext();
        const bool frameVisible = ctx.configured && ctx.hasVideo &&
                                  ctx.movieVisible &&
                                  ctx.frameIndex == movieFrame;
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
          static_cast<std::int64_t>(opts.frames) * 2;
      statsOk =
          frameOk && stepOk && overlayCalls == opts.frames &&
          overlayDraws == expectedOverlayDraws &&
          stats.uploads == static_cast<std::uint64_t>(opts.frames) &&
          stats.uploadFailures == 0 && stats.textureCreates == 1 &&
          stats.textureUpdates ==
              static_cast<std::uint64_t>(std::max(0, opts.frames - 1)) &&
          stats.presents == static_cast<std::uint64_t>(opts.frames) &&
          stats.presentFailures == 0 && stats.beginFailures == 0 &&
          stats.endFailures == 0 &&
          stats.movieDraws == static_cast<std::uint64_t>(opts.frames) &&
          stats.movieSkips == 0 && stats.movieDrawFailures == 0 &&
          stats.overlayCalls == static_cast<std::uint64_t>(opts.frames) &&
          stats.overlayDrawCalls ==
              static_cast<std::uint64_t>(expectedOverlayDraws) &&
          stats.overlayRejects == 0 &&
          stats.explicitTimeTicks == static_cast<std::uint64_t>(opts.frames) &&
          stats.audioClockTicks == 0 && stats.wallTimeTicks == 0 &&
          stats.newFrameTicks == static_cast<std::uint64_t>(opts.frames) &&
          stats.pacingMismatches == 0 && stats.droppedFrames == 0 &&
          pacerStats.ticks == static_cast<std::uint64_t>(opts.frames) &&
          renderStats.frame_index == static_cast<std::uint64_t>(opts.frames) &&
          renderStats.draw_calls ==
              static_cast<std::uint64_t>(opts.frames * 3) &&
          renderStats.rejected_commands == 0 && !renderStats.in_frame;
      if (opts.format != dg::video::PixelFormat::Rgba8) {
        statsOk = statsOk &&
                  stats.yuvUploads == static_cast<std::uint64_t>(opts.frames) &&
                  stats.rgbaUploads == 0;
      } else {
        statsOk = statsOk &&
                  stats.rgbaUploads == static_cast<std::uint64_t>(opts.frames) &&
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
    result = statsOk ? 0 : 3;
  }

  renderer.shutdown();
  if (result != 0) {
    std::printf("video: RESULT FAIL\n");
    return result;
  }
  std::printf("video: RESULT PASS\n");
  return 0;
}
