#include "ps4_video_presenter.h"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <iomanip>
#include <limits>
#include <sstream>

namespace dg::render::ps4 {
namespace {

constexpr double kTimeEpsilon = 1e-9;

double clampUnit(double value) noexcept {
  if (!std::isfinite(value)) {
    return 0.0;
  }
  if (value < 0.0) {
    return 0.0;
  }
  if (value > 1.0) {
    return 1.0;
  }
  return value;
}

double clampLocal(double value, double duration) noexcept {
  if (!std::isfinite(value) || value < 0.0) {
    return 0.0;
  }
  if (duration > 0.0 && value > duration) {
    return duration;
  }
  return value;
}

}  // namespace

Ps4VideoPresenter::Ps4VideoPresenter(Renderer& renderer,
                                     const Ps4VideoPresenterConfig& config)
    : renderer_(&renderer), config_(config) {}

Ps4VideoPresenter::~Ps4VideoPresenter() {
  if (renderer_ != nullptr && renderer_->isInitialized()) {
    std::string ignored;
    if (texture_ != kInvalidTexture) {
      if (renderer_->destroyTexture(texture_, &ignored)) {
        ++stats_.textureDestroys;
      }
    }
    if (moviePipeline_ != kInvalidPipeline) {
      (void)renderer_->destroyPipeline(moviePipeline_, &ignored);
    }
  }
  texture_ = kInvalidTexture;
  moviePipeline_ = kInvalidPipeline;
}

bool Ps4VideoPresenter::fail(std::string* error, const std::string& message) {
  lastError_ = message;
  if (error != nullptr) {
    *error = message;
  }
  return false;
}

bool Ps4VideoPresenter::upload(const dg::video::VideoFrameView& frame,
                               std::string* error) {
  if (renderer_ == nullptr || !renderer_->isInitialized()) {
    ++stats_.uploadFailures;
    return fail(error, "ps4 video presenter: renderer is not initialized");
  }
  if (frame.width > kMaxTextureDimension || frame.height > kMaxTextureDimension) {
    ++stats_.uploadFailures;
    return fail(
        error,
        "ps4 video presenter: frame dimensions exceed max texture dimension");
  }

  std::string convertError;
  if (!dg::video::videoFrameToRgba8(frame, &rgbaScratch_, &convertError,
                                    config_.yuv)) {
    ++stats_.uploadFailures;
    return fail(error, "ps4 video presenter: " +
                           (convertError.empty() ? "frame conversion failed"
                                                 : convertError));
  }
  const std::size_t rgbaBytes =
      static_cast<std::size_t>(frame.width) * frame.height * 4u;

  const bool needsNewTexture = texture_ == kInvalidTexture ||
                               textureWidth_ != frame.width ||
                               textureHeight_ != frame.height;
  if (needsNewTexture) {
    if (texture_ != kInvalidTexture) {
      std::string destroyError;
      if (!renderer_->destroyTexture(texture_, &destroyError)) {
        ++stats_.uploadFailures;
        return fail(error, "ps4 video presenter: destroyTexture failed: " +
                               destroyError);
      }
      ++stats_.textureDestroys;
      texture_ = kInvalidTexture;
      textureWidth_ = 0;
      textureHeight_ = 0;
    }
    TextureDesc desc;
    desc.width = frame.width;
    desc.height = frame.height;
    desc.format = TextureFormat::RGBA8;
    desc.pixels = rgbaScratch_.data();
    desc.pixels_size = rgbaBytes;
    std::string createError;
    const TextureId created = renderer_->createTexture(desc, &createError);
    if (created == kInvalidTexture) {
      ++stats_.uploadFailures;
      return fail(error, "ps4 video presenter: createTexture failed: " +
                             (createError.empty() ? std::string("unknown error")
                                                  : createError));
    }
    texture_ = created;
    textureWidth_ = frame.width;
    textureHeight_ = frame.height;
    ++stats_.textureCreates;
  } else {
    std::string updateError;
    if (!renderer_->updateTexture(texture_, rgbaScratch_.data(), rgbaBytes,
                                  &updateError)) {
      ++stats_.uploadFailures;
      return fail(error, "ps4 video presenter: updateTexture failed: " +
                             (updateError.empty() ? std::string("unknown error")
                                                  : updateError));
    }
    ++stats_.textureUpdates;
  }

  hasFrame_ = true;
  lastFrameIndex_ = frame.frameIndex;
  lastUploadedMediaTime_ = frame.mediaTimeSeconds;
  ++stats_.uploads;
  if (frame.format == dg::video::PixelFormat::Rgba8) {
    ++stats_.rgbaUploads;
  } else {
    ++stats_.yuvUploads;
  }
  return true;
}

void Ps4VideoPresenter::onVideoClosed() {
  if (texture_ != kInvalidTexture && renderer_ != nullptr &&
      renderer_->isInitialized()) {
    std::string ignored;
    if (renderer_->destroyTexture(texture_, &ignored)) {
      ++stats_.textureDestroys;
    }
  }
  texture_ = kInvalidTexture;
  textureWidth_ = 0;
  textureHeight_ = 0;
  hasFrame_ = false;
  lastFrameIndex_ = 0;
  lastUploadedMediaTime_ = 0.0;
  videoInfo_ = dg::video::VideoInfo{};
  configured_ = false;
  pacer_ = dg::video::Ps4FramePacer{};
  masterTime_ = 0.0;
  lastLocalTime_ = 0.0;
  lap_ = 0;
  hasTimelineSample_ = false;
  lastStep_ = dg::video::Ps4FrameStep{};
  lastContext_ = Ps4VideoPresentContext{};
  ++stats_.closedCalls;
}

bool Ps4VideoPresenter::configureVideo(const dg::video::VideoInfo& info,
                                       std::string* error) {
  if (!info.valid()) {
    return fail(error, "ps4 video presenter: invalid video info");
  }
  if (info.width > kMaxTextureDimension || info.height > kMaxTextureDimension) {
    return fail(error,
                "ps4 video presenter: video dimensions exceed max texture "
                "dimension");
  }
  dg::video::Ps4FramePacerConfig pacerConfig;
  pacerConfig.fps = info.fps;
  pacerConfig.frameCount = info.frameCount;
  if (!pacer_.configure(pacerConfig)) {
    return fail(error,
                "ps4 video presenter: invalid pacer configuration (fps must "
                "be finite and > 0, frameCount > 0)");
  }
  videoInfo_ = info;
  configured_ = true;
  masterTime_ = 0.0;
  lastLocalTime_ = 0.0;
  lap_ = 0;
  hasTimelineSample_ = false;
  lastStep_ = dg::video::Ps4FrameStep{};
  ++stats_.configureCalls;
  lastError_.clear();
  return true;
}

bool Ps4VideoPresenter::ensureMoviePipeline(std::string* error) {
  if (moviePipeline_ != kInvalidPipeline) {
    return true;
  }
  PipelineDesc desc;
  desc.topology = PrimitiveTopology::TriangleList;
  desc.blend = BlendMode::Alpha;
  desc.filter = config_.movieFilter;
  desc.wrap = WrapMode::Clamp;
  std::string createError;
  moviePipeline_ = renderer_->createPipeline(desc, &createError);
  if (moviePipeline_ == kInvalidPipeline) {
    return fail(error, "ps4 video presenter: createPipeline failed: " +
                           (createError.empty() ? std::string("unknown error")
                                                : createError));
  }
  return true;
}

Rect Ps4VideoPresenter::fitRect(std::uint32_t contentWidth,
                                std::uint32_t contentHeight,
                                std::uint32_t surfaceWidth,
                                std::uint32_t surfaceHeight) noexcept {
  Rect rect;
  if (contentWidth == 0 || contentHeight == 0 || surfaceWidth == 0 ||
      surfaceHeight == 0) {
    return rect;
  }
  const double cw = static_cast<double>(contentWidth);
  const double ch = static_cast<double>(contentHeight);
  const double sw = static_cast<double>(surfaceWidth);
  const double sh = static_cast<double>(surfaceHeight);
  const double scale = std::min(sw / cw, sh / ch);
  const double width = cw * scale;
  const double height = ch * scale;
  rect.width = static_cast<float>(width);
  rect.height = static_cast<float>(height);
  rect.x = static_cast<float>((sw - width) * 0.5);
  rect.y = static_cast<float>((sh - height) * 0.5);
  return rect;
}

bool Ps4VideoPresenter::present(const Ps4VideoPresenterRequest& request,
                                const Ps4VideoOverlayCallback& overlay,
                                std::string* error) {
  lastError_.clear();
  if (renderer_ == nullptr || !renderer_->isInitialized()) {
    ++stats_.presentFailures;
    return fail(error, "ps4 video presenter: renderer is not initialized");
  }

  const double duration = configured_ ? pacer_.durationSeconds() : 0.0;
  bool forceLocal = false;
  double forcedLocal = 0.0;

  if (request.resetTimeline) {
    masterTime_ = 0.0;
    lap_ = 0;
    lastLocalTime_ = 0.0;
    hasTimelineSample_ = true;
    if (configured_) {
      pacer_.onSeek(0.0);
    }
    forceLocal = true;
    forcedLocal = 0.0;
    ++stats_.timelineResets;
  }

  if (request.seekRequested) {
    const double target = clampLocal(request.seekSeconds, duration);
    masterTime_ = target;
    lap_ = 0;
    lastLocalTime_ = target;
    hasTimelineSample_ = true;
    if (configured_) {
      pacer_.onSeek(target);
    }
    forceLocal = true;
    forcedLocal = target;
    ++stats_.seekResets;
  }

  double local = 0.0;
  bool haveLocal = forceLocal;
  if (forceLocal) {
    local = forcedLocal;
  } else if (duration > 0.0) {
    bool audioDriven = false;
    const dg::video::AudioClock* clock = request.audioClock;
    // Audio master clock: absolute epoch timeline including loop repetition.
    // Ended ticks intentionally bypass the clock so the pacer settles on the
    // last frame at t = duration.
    if (!request.ended && clock != nullptr && clock->available() &&
        clock->isPlaying()) {
      const double audioTime = clock->mediaTimeSeconds();
      if (std::isfinite(audioTime)) {
        audioDriven = true;
        const double clamped = audioTime > 0.0 ? audioTime : 0.0;
        masterTime_ = clamped;
        std::int64_t audioLap = static_cast<std::int64_t>(
            std::floor((clamped + kTimeEpsilon) / duration));
        if (audioLap < 0) {
          audioLap = 0;
        }
        double audioLocal =
            clamped - static_cast<double>(audioLap) * duration;
        if (audioLocal < 0.0) {
          audioLocal = 0.0;
        }
        if (audioLocal >= duration) {
          audioLocal = std::nextafter(duration, 0.0);
        }
        if (hasTimelineSample_ && audioLap != lap_) {
          if (audioLap > lap_) {
            ++stats_.loopResets;
          } else {
            ++stats_.timelineResets;
          }
          if (configured_) {
            pacer_.onSeek(audioLocal);
          }
        } else if (hasTimelineSample_ &&
                   audioLocal + 1e-6 < lastLocalTime_) {
          // External clock repositioned backwards within the same lap.
          ++stats_.timelineResets;
          if (configured_) {
            pacer_.onSeek(audioLocal);
          }
        }
        lap_ = audioLap;
        local = audioLocal;
        lastLocalTime_ = local;
        hasTimelineSample_ = true;
        haveLocal = true;
        ++stats_.audioClockTicks;
      }
    }

    // Explicit clip-local media time with loop unwrapping.
    if (!audioDriven && request.hasMediaTime) {
      const double sample = clampLocal(request.mediaTimeSeconds, duration);
      if (request.loopsCrossed > 0) {
        lap_ += static_cast<std::int64_t>(request.loopsCrossed);
        ++stats_.loopResets;
        if (configured_) {
          pacer_.onSeek(sample);
        }
      } else if (hasTimelineSample_ && sample + 1e-6 < lastLocalTime_ &&
                 !request.ended) {
        // Backward jump without an explicit seek/reset: reposition (covers a
        // caller that restarts playback without resetTimeline).
        ++stats_.timelineResets;
        if (configured_) {
          pacer_.onSeek(sample);
        }
      }
      local = sample;
      masterTime_ = static_cast<double>(lap_) * duration + sample;
      lastLocalTime_ = sample;
      hasTimelineSample_ = true;
      haveLocal = true;
      ++stats_.explicitTimeTicks;
    }

    // Wall-clock fallback (no audio clock and no explicit media time).
    if (!haveLocal) {
      double dt = request.deltaSeconds;
      if (!std::isfinite(dt) || dt < 0.0) {
        dt = 0.0;
      }
      const double rate =
          (std::isfinite(request.playbackRate) && request.playbackRate > 0.0)
              ? request.playbackRate
              : 1.0;
      if (request.playing && !request.ended) {
        masterTime_ += dt * rate;
      }
      std::int64_t newLap = static_cast<std::int64_t>(
          std::floor((masterTime_ + kTimeEpsilon) / duration));
      if (newLap < 0) {
        newLap = 0;
      }
      if (newLap != lap_) {
        const std::int64_t previousLap = lap_;
        lap_ = newLap;
        if (lap_ > previousLap) {
          ++stats_.loopResets;
        } else {
          ++stats_.timelineResets;
        }
        double wrapLocal = masterTime_ - static_cast<double>(lap_) * duration;
        if (wrapLocal < 0.0) {
          wrapLocal = 0.0;
        }
        if (wrapLocal >= duration) {
          wrapLocal = std::nextafter(duration, 0.0);
        }
        if (configured_) {
          pacer_.onSeek(wrapLocal);
        }
      }
      local = masterTime_ - static_cast<double>(lap_) * duration;
      if (local < 0.0) {
        local = 0.0;
      }
      if (local >= duration) {
        local = std::nextafter(duration, 0.0);
      }
      lastLocalTime_ = local;
      hasTimelineSample_ = true;
      ++stats_.wallTimeTicks;
    }
  }

  if (request.ended && duration > 0.0) {
    local = duration;
  }

  dg::video::Ps4FrameStep step{};
  if (configured_) {
    step = pacer_.advance(local);
    if (step.newFrame) {
      ++stats_.newFrameTicks;
    }
    if (step.repeated) {
      ++stats_.repeatedTicks;
    }
    if (step.ended) {
      ++stats_.endedTicks;
    }
    stats_.droppedFrames += step.droppedFrames;
    if ((step.newFrame || step.repeated || step.ended) && hasFrame_ &&
        step.frameIndex != lastFrameIndex_) {
      ++stats_.pacingMismatches;
    }
  }
  lastStep_ = step;

  const double opacity = clampUnit(request.opacity);
  const bool movieVisible = config_.drawMovie && hasFrame_ &&
                            texture_ != kInvalidTexture && opacity > 0.0;
  if (movieVisible) {
    if (!ensureMoviePipeline(error)) {
      ++stats_.presentFailures;
      ++stats_.movieDrawFailures;
      return false;
    }
  }

  std::string renderError;
  if (!renderer_->beginFrame(config_.clearColor, &renderError)) {
    ++stats_.beginFailures;
    ++stats_.presentFailures;
    return fail(error, "ps4 video presenter: beginFrame failed: " +
                           (renderError.empty() ? std::string("unknown error")
                                                : renderError));
  }

  bool frameFailed = false;
  Rect movieRect{};
  if (movieVisible) {
    movieRect = fitRect(textureWidth_, textureHeight_, renderer_->width(),
                        renderer_->height());
    Color tint = Color::white();
    const long alpha = std::lround(opacity * 255.0);
    tint.a = static_cast<std::uint8_t>(
        std::max(0L, std::min(255L, alpha)));
    std::string drawError;
    if (renderer_->drawRect(moviePipeline_, texture_, movieRect, tint,
                            UvRect::full(), &drawError)) {
      ++stats_.movieDraws;
    } else {
      ++stats_.movieDrawFailures;
      frameFailed = true;
      lastError_ = "ps4 video presenter: movie draw failed: " +
                   (drawError.empty() ? std::string("unknown error")
                                      : drawError);
    }
  } else {
    ++stats_.movieSkips;
  }

  Ps4VideoPresentContext context{};
  context.surfaceWidth = renderer_->width();
  context.surfaceHeight = renderer_->height();
  context.hasVideo = hasFrame_ && texture_ != kInvalidTexture;
  context.configured = configured_;
  context.frameIndex = hasFrame_ ? lastFrameIndex_ : kNoVideoFrame;
  context.pacerFrameIndex =
      (configured_ && (step.newFrame || step.repeated || step.ended))
          ? step.frameIndex
          : kNoVideoFrame;
  context.mediaTimeSeconds = local;
  context.masterTimeSeconds = masterTime_;
  context.lap = lap_;
  context.durationSeconds = duration;
  context.opacity = opacity;
  context.playing = request.playing;
  context.ended = request.ended;
  context.paused = !request.playing && !request.ended;
  context.newFrame = step.newFrame;
  context.repeated = step.repeated;
  context.pacerConfigured = configured_;
  context.droppedFrames = step.droppedFrames;
  context.movieRect = movieRect;
  context.movieVisible = movieVisible;
  lastContext_ = context;

  if (overlay) {
    ++stats_.overlayCalls;
    const RenderStats before = renderer_->stats();
    std::string overlayError;
    const bool overlayOk = overlay(*renderer_, context, &overlayError);
    const RenderStats after = renderer_->stats();
    if (after.draw_calls > before.draw_calls) {
      stats_.overlayDrawCalls += after.draw_calls - before.draw_calls;
    }
    const bool rejectedCommands =
        after.rejected_commands > before.rejected_commands;
    if (!overlayOk || rejectedCommands) {
      ++stats_.overlayRejects;
      if (!frameFailed) {
        frameFailed = true;
        std::string message = "ps4 video presenter: overlay rejected";
        if (!overlayError.empty()) {
          message += ": " + overlayError;
        } else if (rejectedCommands) {
          message += " (renderer rejected overlay draw commands)";
        }
        lastError_ = message;
      }
    }
  }

  std::string endError;
  const bool endedOk = renderer_->endFrame(&endError);
  if (!endedOk) {
    ++stats_.endFailures;
    if (!frameFailed) {
      frameFailed = true;
      lastError_ = "ps4 video presenter: endFrame failed: " +
                   (endError.empty() ? std::string("unknown error")
                                     : endError);
    }
  } else {
    ++stats_.presents;
  }

  if (frameFailed) {
    ++stats_.presentFailures;
    if (error != nullptr) {
      *error = lastError_;
    }
    return false;
  }
  return true;
}

std::string Ps4VideoPresenter::makeReport() const {
  std::ostringstream out;
  out << "ps4_video_presenter\n";
  out << "  backend="
      << (renderer_ != nullptr ? renderer_->backendName() : "none") << "\n";
  out << "  configured=" << (configured_ ? 1 : 0) << "\n";
  out << "  video_format="
      << dg::video::pixelFormatName(videoInfo_.format)
      << " width=" << videoInfo_.width << " height=" << videoInfo_.height
      << " fps=" << std::fixed << std::setprecision(3) << videoInfo_.fps
      << " frames=" << videoInfo_.frameCount
      << " duration=" << std::setprecision(6) << videoInfo_.durationSeconds()
      << "\n";
  out << "  texture=" << texture_ << " width=" << textureWidth_
      << " height=" << textureHeight_ << " has_frame=" << (hasFrame_ ? 1 : 0)
      << " last_frame=" << lastFrameIndex_ << " uploaded_media_time="
      << std::setprecision(6) << lastUploadedMediaTime_ << "\n";
  out << "  timeline master=" << std::setprecision(6) << masterTime_
      << " local=" << lastLocalTime_ << " lap=" << lap_ << " step_frame="
      << ((configured_ && (lastStep_.newFrame || lastStep_.repeated ||
                           lastStep_.ended))
              ? lastStep_.frameIndex
              : kNoVideoFrame)
      << " step_new=" << (lastStep_.newFrame ? 1 : 0)
      << " step_repeated=" << (lastStep_.repeated ? 1 : 0)
      << " step_ended=" << (lastStep_.ended ? 1 : 0)
      << " step_dropped=" << lastStep_.droppedFrames << "\n";
  out << "  uploads=" << stats_.uploads << " rgba=" << stats_.rgbaUploads
      << " yuv=" << stats_.yuvUploads
      << " upload_failures=" << stats_.uploadFailures << "\n";
  out << "  texture_creates=" << stats_.textureCreates
      << " texture_updates=" << stats_.textureUpdates
      << " texture_destroys=" << stats_.textureDestroys << "\n";
  out << "  presents=" << stats_.presents
      << " present_failures=" << stats_.presentFailures
      << " movie_draws=" << stats_.movieDraws
      << " movie_skips=" << stats_.movieSkips
      << " movie_draw_failures=" << stats_.movieDrawFailures << "\n";
  out << "  overlay_calls=" << stats_.overlayCalls
      << " overlay_draw_calls=" << stats_.overlayDrawCalls
      << " overlay_rejects=" << stats_.overlayRejects
      << " begin_failures=" << stats_.beginFailures
      << " end_failures=" << stats_.endFailures << "\n";
  out << "  configure_calls=" << stats_.configureCalls
      << " closed_calls=" << stats_.closedCalls << "\n";
  out << "  ticks audio=" << stats_.audioClockTicks
      << " explicit=" << stats_.explicitTimeTicks
      << " wall=" << stats_.wallTimeTicks
      << " seeks=" << stats_.seekResets << " loop_resets="
      << stats_.loopResets << " timeline_resets=" << stats_.timelineResets
      << "\n";
  out << "  step_summary new=" << stats_.newFrameTicks
      << " repeated=" << stats_.repeatedTicks
      << " ended=" << stats_.endedTicks
      << " dropped=" << stats_.droppedFrames
      << " pacing_mismatches=" << stats_.pacingMismatches << "\n";
  const dg::video::Ps4FramePacerStats& pacerStats = pacer_.stats();
  out << "  pacer ticks=" << pacerStats.ticks
      << " frames_presented=" << pacerStats.framesPresented
      << " repeated=" << pacerStats.repeatedTicks
      << " dropped=" << pacerStats.droppedFrames
      << " ended=" << pacerStats.endedTicks
      << " late=" << pacerStats.latePresentations
      << " seeks=" << pacerStats.seeks << "\n";
  out << "  videoout_owner=gnm_device videoout_opens_by_presenter=0 "
         "flip_queue=gnm_device_async_triple_buffer\n";
  out << "  filters="
      << (config_.movieFilter == FilterMode::Linear ? "linear" : "nearest")
      << " draw_movie=" << (config_.drawMovie ? 1 : 0) << "\n";
  if (!lastError_.empty()) {
    out << "  last_error=" << lastError_ << "\n";
  }
  return out.str();
}

}  // namespace dg::render::ps4
