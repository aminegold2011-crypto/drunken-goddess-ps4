// Fam character animation and trick sequence runtime implementation (task g04).
#include "gameplay/fam_runtime.h"

#include <algorithm>
#include <cmath>
#include <limits>
#include <utility>

#include "video/host_sources.h"
#include "video/video_player.h"

namespace dg::gameplay::fam {
namespace {

std::string media_asset_name(const FamAnimation& anim) {
  if (anim.backend == Backend::Media) {
    return anim.media_source;
  }
  return anim.has_flipbook ? anim.flipbook.front : std::string();
}

// d11 VideoPlayer::open() calls source->open(uri) with the URI string the
// runtime supplies (the manifest media name). Resolvers built on the host
// sources (openDgfvFileSource / openHostDirectorySource) return a source that
// is already open against its real file path, so re-opening it with the media
// name would fail. This adapter keeps an already-open source open and only
// forwards open() for unopened sources (e.g. decode hooks that open lazily).
class ResolvedVideoSource final : public dg::video::VideoSource {
 public:
  explicit ResolvedVideoSource(std::unique_ptr<dg::video::VideoSource> inner)
      : inner_(std::move(inner)) {}

  bool open(const std::string& uri, std::string* error) override {
    if (inner_->isOpen() && inner_->info().valid()) {
      return true;
    }
    return inner_->open(uri, error);
  }
  void close() override { inner_->close(); }
  bool isOpen() const override { return inner_->isOpen(); }
  const dg::video::VideoInfo& info() const override { return inner_->info(); }
  bool readFrame(std::uint32_t frameIndex, std::vector<std::uint8_t>& outRgba,
                 std::string* error) override {
    return inner_->readFrame(frameIndex, outRgba, error);
  }
  const char* backendName() const noexcept override {
    return inner_->backendName();
  }
  bool isHardwareAccelerated() const noexcept override {
    return inner_->isHardwareAccelerated();
  }

 private:
  std::unique_ptr<dg::video::VideoSource> inner_;
};

std::unique_ptr<dg::video::VideoSource> wrap_resolved_source(
    std::unique_ptr<dg::video::VideoSource> source) {
  if (!source) {
    return nullptr;
  }
  return std::make_unique<ResolvedVideoSource>(std::move(source));
}

}  // namespace

// ---------------------------------------------------------------------------
// Flipbook timeline
// ---------------------------------------------------------------------------

FamFlipbookTimeline::FamFlipbookTimeline(const FamFlipbook& flipbook)
    : name_(flipbook.name),
      fps_(flipbook.fps > 0.0 ? flipbook.fps : 24.0),
      frame_count_(flipbook.num_frames),
      runs_(flipbook.runs) {
  std::uint32_t cumulative = 0;
  run_frame_ends_.reserve(runs_.size());
  for (const FamFlipbookRun& run : runs_) {
    cumulative += run.frames;
    run_frame_ends_.push_back(cumulative);
  }
  if (frame_count_ == 0) {
    frame_count_ = cumulative;
  }
  duration_ = frame_count_ > 0
                  ? static_cast<double>(frame_count_) / fps_
                  : 0.0;
}

std::uint32_t FamFlipbookTimeline::frame_at(double seconds) const noexcept {
  if (frame_count_ == 0 || !(fps_ > 0.0)) {
    return 0;
  }
  double t = seconds;
  if (!(t > 0.0) || !std::isfinite(t)) {
    t = 0.0;
  }
  double scaled = std::floor(t * fps_ + kFamTimeEpsilon);
  if (scaled < 0.0) {
    scaled = 0.0;
  }
  if (scaled >= static_cast<double>(frame_count_)) {
    scaled = static_cast<double>(frame_count_ - 1);
  }
  return static_cast<std::uint32_t>(scaled);
}

std::size_t FamFlipbookTimeline::run_index_at(
    std::uint32_t frame) const noexcept {
  const auto it =
      std::upper_bound(run_frame_ends_.begin(), run_frame_ends_.end(), frame);
  return static_cast<std::size_t>(it - run_frame_ends_.begin());
}

const FamFlipbookRun* FamFlipbookTimeline::run_at(
    std::uint32_t frame) const noexcept {
  const std::size_t index = run_index_at(frame);
  if (index >= runs_.size()) {
    return nullptr;
  }
  return &runs_[index];
}

std::string FamFlipbookTimeline::sprite_at(std::uint32_t frame) const {
  const FamFlipbookRun* run = run_at(frame);
  return run != nullptr ? run->sprite : std::string();
}

std::string FamFlipbookTimeline::texture_at(std::uint32_t frame) const {
  const FamFlipbookRun* run = run_at(frame);
  return run != nullptr ? run->texture : std::string();
}

// ---------------------------------------------------------------------------
// Host media resolver
// ---------------------------------------------------------------------------

FamMediaSourceResolver make_host_media_resolver(std::string directory) {
  return [directory = std::move(directory)](
             const FamMediaSource& media,
             std::string* error) -> std::unique_ptr<dg::video::VideoSource> {
    dg::video::DirectoryFrameHints hints;
    hints.width = media.width;
    hints.height = media.height;
    hints.fps = media.fps;
    hints.frameCount = media.frame_count;
    const auto join = [&directory](const std::string& leaf) {
      if (directory.empty()) {
        return leaf;
      }
      const char last = directory.back();
      if (last == '/' || last == '\\') {
        return directory + leaf;
      }
      return directory + '/' + leaf;
    };
    const std::string leaf =
        media.mp4_filename.empty() ? media.name : media.mp4_filename;
    const std::string candidates[2] = {join(leaf), join(media.name)};
    std::string first_error;
    for (int i = 0; i < 2; ++i) {
      if (i == 1 && candidates[1] == candidates[0]) {
        break;
      }
      std::string open_error;
      auto source = dg::video::openHostSource(candidates[i], hints, &open_error);
      if (source) {
        return source;
      }
      if (first_error.empty()) {
        first_error = open_error;
      }
    }
    if (error != nullptr) {
      *error = first_error.empty()
                   ? "host media not found for '" + media.name + "'"
                   : first_error;
    }
    return nullptr;
  };
}

// ---------------------------------------------------------------------------
// FamCharacterRuntime
// ---------------------------------------------------------------------------

FamCharacterRuntime::FamCharacterRuntime(const FamManifest& manifest,
                                         FamCharacterConfig config)
    : manifest_(&manifest), config_(std::move(config)) {}

FamCharacterRuntime::~FamCharacterRuntime() {
  if (video_) {
    video_->close();
    video_.reset();
  }
  if (preloaded_video_) {
    preloaded_video_->close();
    preloaded_video_.reset();
  }
}

void FamCharacterRuntime::set_media_resolver(FamMediaSourceResolver resolver) {
  config_.media_resolver = std::move(resolver);
}

void FamCharacterRuntime::set_video_uploader(
    dg::video::VideoFrameUploader* uploader) {
  config_.video_uploader = uploader;
}

void FamCharacterRuntime::set_callbacks(FamCharacterCallbacks callbacks) {
  callbacks_ = std::move(callbacks);
}

void FamCharacterRuntime::set_event_listener(
    std::function<void(const FamEvent&)> listener) {
  event_listener_ = std::move(listener);
}

void FamCharacterRuntime::emit(FamEvent event) {
  events_.push_back(event);
  if (event_listener_) {
    event_listener_(event);
  }
  if (callbacks_.on_event) {
    callbacks_.on_event(event);
  }
}

void FamCharacterRuntime::transition_state(FamPlaybackState next) {
  if (state_ == next) {
    return;
  }
  const FamPlaybackState old = state_;
  state_ = next;
  if (callbacks_.on_state_changed) {
    callbacks_.on_state_changed(old, next);
  }
}

void FamCharacterRuntime::close_video(bool emit_closed_event) {
  if (!video_) {
    return;
  }
  const bool was_open = video_->isOpen();
  if (was_open) {
    video_->close();
  }
  if (was_open && emit_closed_event && current_ != nullptr) {
    FamEvent event;
    event.type = FamEventType::MediaClosed;
    event.animation = current_->name;
    event.asset = current_->media_source;
    event.time_seconds = elapsed_;
    emit(std::move(event));
  }
  video_.reset();
}

void FamCharacterRuntime::clear_flipbook() {
  front_timeline_.reset();
  back_timeline_.reset();
  front_frame_ = kNoFrame;
  back_frame_ = kNoFrame;
}

void FamCharacterRuntime::emit_flipbook_frames() {
  if (current_ == nullptr) {
    return;
  }
  const auto emit_layer = [this](const FamFlipbookTimeline* timeline,
                                 std::uint32_t& frame_state,
                                 const char* layer) {
    if (timeline == nullptr || !timeline->valid()) {
      return;
    }
    const std::uint32_t frame = timeline->frame_at(elapsed_);
    if (frame == frame_state) {
      return;
    }
    frame_state = frame;
    FamEvent event;
    event.type = FamEventType::FrameChanged;
    event.animation = current_->name;
    event.asset = timeline->flipbook_name();
    event.layer = layer;
    event.detail = timeline->texture_at(frame);
    event.frame_index = frame;
    event.loop_index = loops_completed_;
    event.time_seconds = elapsed_;
    emit(std::move(event));
  };
  emit_layer(front_timeline_.get(), front_frame_, "front");
  emit_layer(back_timeline_.get(), back_frame_, "back");
}

bool FamCharacterRuntime::can_reuse_preloaded(
    const std::string& animation_name) const noexcept {
  return preloaded_video_ != nullptr && preloaded_name_ == animation_name;
}

bool FamCharacterRuntime::open_media_for(
    const FamAnimation& anim, const FamMediaSource& media, bool loop,
    double rate, bool use_preload, std::unique_ptr<dg::video::VideoSource> source,
    std::string* error) {
  (void)anim;
  if (use_preload && preloaded_video_) {
    video_ = std::move(preloaded_video_);
    preloaded_video_.reset();
    preloaded_name_.clear();
    video_->setLoopCount(loop ? -1 : 0);
    if (!video_->setPlaybackRate(rate)) {
      if (error != nullptr) {
        *error = "invalid playback rate";
      }
      video_.reset();
      return false;
    }
    if (!video_->seek(0.0)) {
      if (error != nullptr) {
        *error = "failed to seek preloaded video";
      }
      video_.reset();
      return false;
    }
    return true;
  }
  auto player = std::make_unique<dg::video::VideoPlayer>();
  dg::video::PlaybackOptions options;
  options.loopCount = loop ? -1 : 0;
  options.playbackRate = rate;
  options.autoplay = false;
  options.audioStallTimeoutSeconds = config_.media_stall_timeout_seconds;
  std::string open_error;
  if (!player->open(std::move(source), media.name, options,
                    config_.video_uploader, nullptr, &open_error)) {
    if (error != nullptr) {
      *error = open_error.empty() ? "video open failed" : open_error;
    }
    return false;
  }
  video_ = std::move(player);
  return true;
}

bool FamCharacterRuntime::start_and_present_video(std::string* error) {
  if (!video_ || !video_->isOpen()) {
    if (error != nullptr) {
      *error = "video is not open";
    }
    return false;
  }
  video_->play();
  const dg::video::UpdateResult update = video_->update(0.0);
  if (update.uploadFailed) {
    const std::string message =
        video_->lastError().empty() ? "video upload failed" : video_->lastError();
    last_error_ = message;
    FamEvent event;
    event.type = FamEventType::MediaUploadFailed;
    event.animation = current_ != nullptr ? current_->name : std::string();
    event.asset = current_ != nullptr ? current_->media_source : std::string();
    event.detail = message;
    event.frame_index = update.frameIndex;
    event.time_seconds = update.mediaTimeSeconds;
    emit(std::move(event));
    if (error != nullptr) {
      *error = message;
    }
    return false;
  }
  if (update.framePresented) {
    FamEvent event;
    event.type = FamEventType::VideoFramePresented;
    event.animation = current_ != nullptr ? current_->name : std::string();
    event.asset = current_ != nullptr ? current_->media_source : std::string();
    event.frame_index = update.frameIndex;
    event.time_seconds = update.mediaTimeSeconds;
    event.loop_index = loops_completed_;
    emit(std::move(event));
  }
  return true;
}

FamPlayResult FamCharacterRuntime::play(std::string_view animation_name,
                                        const FamPlayRequest& request) {
  FamPlayResult result;
  const std::string requested_name(animation_name);
  result.animation = requested_name;
  const auto fail_play = [this, &result](const std::string& message) {
    last_error_ = message;
    result.ok = false;
    result.error = message;
    FamEvent event;
    event.type = FamEventType::PlaybackFailed;
    event.animation = result.animation;
    if (manifest_ != nullptr) {
      if (const FamAnimation* failed = manifest_->find_animation(result.animation)) {
        if (failed->backend == Backend::Media) {
          event.asset = failed->media_source;
        } else if (failed->has_flipbook) {
          event.asset = failed->flipbook.front;
        }
      }
    }
    event.detail = message;
    event.time_seconds = elapsed_;
    emit(std::move(event));
    return result;
  };

  if (manifest_ == nullptr) {
    return fail_play("Fam manifest is null");
  }
  const FamAnimation* anim = manifest_->find_animation(animation_name);
  if (anim == nullptr) {
    return fail_play("unknown Fam animation '" + requested_name + "'");
  }
  result.animation = anim->name;

  double rate = request.playback_rate;
  if (!(rate > 0.0) || !std::isfinite(rate)) {
    rate = 1.0;
  }
  const bool target_loop = request.loop_override.value_or(anim->loop);

  const FamMediaSource* media = nullptr;
  if (anim->backend == Backend::Media) {
    if (config_.video_uploader == nullptr) {
      return fail_play("media animation '" + anim->name +
                       "' requires a video frame uploader");
    }
    media = manifest_->find_media_source(anim->media_source);
    if (media == nullptr) {
      return fail_play("animation '" + anim->name +
                       "' references missing media source '" +
                       anim->media_source + "'");
    }
    if (!can_reuse_preloaded(anim->name) && !config_.media_resolver) {
      return fail_play("media animation '" + anim->name +
                       "' requires a media source resolver");
    }
  } else {
    if (!anim->has_flipbook) {
      return fail_play("flipbook animation '" + anim->name +
                       "' has no flipbook reference");
    }
    if (manifest_->find_flipbook(anim->flipbook.front) == nullptr) {
      return fail_play("flipbook animation '" + anim->name +
                       "' references missing front flipbook '" +
                       anim->flipbook.front + "'");
    }
    if (!anim->flipbook.back.empty() &&
        manifest_->find_flipbook(anim->flipbook.back) == nullptr) {
      return fail_play("flipbook animation '" + anim->name +
                       "' references missing back flipbook '" +
                       anim->flipbook.back + "'");
    }
  }

  const bool same_animation = (current_ == anim);
  const bool was_active = (state_ == FamPlaybackState::Playing ||
                           state_ == FamPlaybackState::Paused);
  const bool replay_path = same_animation && state_ != FamPlaybackState::Failed;

  // ---------------------------------------------------------------------
  // Same-animation replay path (no AnimationInterrupted event).
  // ---------------------------------------------------------------------
  if (replay_path) {
    const bool emit_replayed = was_active;
    result.replayed = true;
    result.started_new = !was_active;

    if (anim->backend == Backend::Flipbook) {
      elapsed_ = 0.0;
      loops_completed_ = 0;
      loop_effective_ = target_loop;
      playback_rate_ = rate;
      current_request_ = request;
      front_frame_ = kNoFrame;
      back_frame_ = kNoFrame;
      duration_ = std::max(
          front_timeline_ ? front_timeline_->duration_seconds() : 0.0,
          back_timeline_ ? back_timeline_->duration_seconds() : 0.0);
      transition_state(FamPlaybackState::Playing);
      FamEvent event;
      event.type = emit_replayed ? FamEventType::AnimationReplayed
                                 : FamEventType::AnimationStarted;
      event.animation = anim->name;
      event.asset = anim->flipbook.front;
      event.detail = emit_replayed ? "restart" : "restart_from_completed";
      event.time_seconds = 0.0;
      emit(std::move(event));
      if (!emit_replayed && callbacks_.on_animation_started) {
        callbacks_.on_animation_started(*anim);
      }
      emit_flipbook_frames();
      result.ok = true;
      return result;
    }

    // Media replay.
    const bool reopen = anim->reopen_on_replay || request.force_restart;
    if (!reopen) {
      if (!video_ || !video_->isOpen()) {
        return fail_play("media player for '" + anim->name + "' is not open");
      }
      video_->setLoopCount(target_loop ? -1 : 0);
      if (!video_->setPlaybackRate(rate)) {
        return fail_play("invalid playback rate for '" + anim->name + "'");
      }
      if (!video_->seek(0.0)) {
        return fail_play("failed to seek media for '" + anim->name + "'");
      }
      elapsed_ = 0.0;
      loops_completed_ = 0;
      loop_effective_ = target_loop;
      playback_rate_ = rate;
      current_request_ = request;
      duration_ = video_->durationSeconds();
      transition_state(FamPlaybackState::Playing);
      FamEvent event;
      event.type = emit_replayed ? FamEventType::AnimationReplayed
                                 : FamEventType::AnimationStarted;
      event.animation = anim->name;
      event.asset = anim->media_source;
      event.detail = emit_replayed ? "seek" : "restart_from_completed";
      event.time_seconds = 0.0;
      emit(std::move(event));
      if (!emit_replayed && callbacks_.on_animation_started) {
        callbacks_.on_animation_started(*anim);
      }
      std::string start_error;
      if (!start_and_present_video(&start_error)) {
        transition_state(FamPlaybackState::Failed);
        result.ok = false;
        result.error = start_error;
        result.started_new = false;
        return result;
      }
      result.ok = true;
      return result;
    }

    // Reopen replay: resolve the replacement source before disturbing the
    // currently open player.
    const bool use_preload = can_reuse_preloaded(anim->name);
    std::unique_ptr<dg::video::VideoSource> prepared;
    if (!use_preload) {
      if (!config_.media_resolver) {
        return fail_play("media animation '" + anim->name +
                         "' requires a media source resolver");
      }
      std::string resolve_error;
      prepared = wrap_resolved_source(
          config_.media_resolver(*media, &resolve_error));
      if (!prepared) {
        return fail_play("failed to open media source '" + media->name +
                         "': " +
                         (resolve_error.empty() ? "resolver returned null"
                                                : resolve_error));
      }
    }
    elapsed_ = 0.0;
    loops_completed_ = 0;
    loop_effective_ = target_loop;
    playback_rate_ = rate;
    current_request_ = request;
    transition_state(FamPlaybackState::Playing);
    FamEvent replay_event;
    replay_event.type = emit_replayed ? FamEventType::AnimationReplayed
                                      : FamEventType::AnimationStarted;
    replay_event.animation = anim->name;
    replay_event.asset = anim->media_source;
    replay_event.detail = "reopen";
    replay_event.time_seconds = 0.0;
    emit(std::move(replay_event));
    if (!emit_replayed && callbacks_.on_animation_started) {
      callbacks_.on_animation_started(*anim);
    }
    close_video(true);
    std::string open_error;
    if (!open_media_for(*anim, *media, target_loop, rate, use_preload,
                        std::move(prepared), &open_error)) {
      transition_state(FamPlaybackState::Failed);
      last_error_ = open_error;
      FamEvent failed;
      failed.type = FamEventType::PlaybackFailed;
      failed.animation = anim->name;
      failed.asset = anim->media_source;
      failed.detail = open_error;
      failed.time_seconds = 0.0;
      emit(std::move(failed));
      result.ok = false;
      result.error = open_error;
      return result;
    }
    result.reopened_media = true;
    result.interrupted_previous = false;
    duration_ = video_->durationSeconds();
    FamEvent opened;
    opened.type = FamEventType::MediaOpened;
    opened.animation = anim->name;
    opened.asset = anim->media_source;
    opened.detail = use_preload ? "preload" : "";
    opened.time_seconds = 0.0;
    emit(std::move(opened));
    std::string start_error;
    if (!start_and_present_video(&start_error)) {
      transition_state(FamPlaybackState::Failed);
      result.ok = false;
      result.error = start_error;
      result.started_new = false;
      return result;
    }
    result.ok = true;
    return result;
  }

  // ---------------------------------------------------------------------
  // Fresh start: different DA, no current DA, or previous state Failed.
  // Validate/resolve before interrupting the current animation.
  // ---------------------------------------------------------------------
  const bool use_preload =
      anim->backend == Backend::Media && can_reuse_preloaded(anim->name);
  std::unique_ptr<dg::video::VideoSource> prepared;
  if (anim->backend == Backend::Media && !use_preload) {
    if (!config_.media_resolver) {
      return fail_play("media animation '" + anim->name +
                       "' requires a media source resolver");
    }
    std::string resolve_error;
    prepared =
        wrap_resolved_source(config_.media_resolver(*media, &resolve_error));
    if (!prepared) {
      return fail_play("failed to open media source '" + media->name + "': " +
                       (resolve_error.empty() ? "resolver returned null"
                                              : resolve_error));
    }
  }

  // Committed from here on. Drop an unrelated preload before closing media.
  if (preloaded_video_ && !use_preload) {
    preloaded_video_->close();
    preloaded_video_.reset();
    preloaded_name_.clear();
  }

  if (current_ != nullptr) {
    const FamAnimation* old = current_;
    if (was_active) {
      FamEvent interrupted;
      interrupted.type = FamEventType::AnimationInterrupted;
      interrupted.animation = old->name;
      interrupted.asset = media_asset_name(*old);
      interrupted.detail = "replaced";
      interrupted.time_seconds = elapsed_;
      emit(std::move(interrupted));
      if (callbacks_.on_animation_interrupted) {
        callbacks_.on_animation_interrupted(*old, "replaced");
      }
      result.interrupted_previous = true;
    }
    close_video(true);
    clear_flipbook();
    current_ = nullptr;
  } else {
    close_video(false);
    clear_flipbook();
  }

  current_ = anim;
  current_request_ = request;
  elapsed_ = 0.0;
  duration_ = anim->duration_seconds;
  loops_completed_ = 0;
  loop_effective_ = target_loop;
  playback_rate_ = rate;
  front_frame_ = kNoFrame;
  back_frame_ = kNoFrame;

  if (anim->backend == Backend::Flipbook) {
    const FamFlipbook* front =
        manifest_->find_flipbook(anim->flipbook.front);
    const FamFlipbook* back =
        anim->flipbook.back.empty()
            ? nullptr
            : manifest_->find_flipbook(anim->flipbook.back);
    front_timeline_ = std::make_unique<FamFlipbookTimeline>(*front);
    if (back != nullptr) {
      back_timeline_ = std::make_unique<FamFlipbookTimeline>(*back);
    }
    duration_ = std::max(
        front_timeline_->duration_seconds(),
        back_timeline_ ? back_timeline_->duration_seconds() : 0.0);
    transition_state(FamPlaybackState::Playing);
    FamEvent event;
    event.type = FamEventType::AnimationStarted;
    event.animation = anim->name;
    event.asset = anim->flipbook.front;
    event.detail = request.tag;
    event.time_seconds = 0.0;
    emit(std::move(event));
    if (callbacks_.on_animation_started) {
      callbacks_.on_animation_started(*anim);
    }
    emit_flipbook_frames();
    result.ok = true;
    result.started_new = true;
    return result;
  }

  // Media fresh start: open the player before emitting AnimationStarted so a
  // failed open does not leave a phantom started event.
  std::string open_error;
  if (!open_media_for(*anim, *media, target_loop, rate, use_preload,
                      std::move(prepared), &open_error)) {
    current_ = nullptr;
    duration_ = 0.0;
    transition_state(FamPlaybackState::Failed);
    return fail_play("failed to open media for '" + anim->name + "': " +
                     open_error);
  }
  duration_ = video_->durationSeconds();
  transition_state(FamPlaybackState::Playing);
  {
    FamEvent event;
    event.type = FamEventType::AnimationStarted;
    event.animation = anim->name;
    event.asset = anim->media_source;
    event.detail = request.tag;
    event.time_seconds = 0.0;
    emit(std::move(event));
    if (callbacks_.on_animation_started) {
      callbacks_.on_animation_started(*anim);
    }
    FamEvent opened;
    opened.type = FamEventType::MediaOpened;
    opened.animation = anim->name;
    opened.asset = anim->media_source;
    opened.detail = use_preload ? "preload" : "";
    opened.time_seconds = 0.0;
    emit(std::move(opened));
  }
  std::string start_error;
  if (!start_and_present_video(&start_error)) {
    transition_state(FamPlaybackState::Failed);
    result.ok = false;
    result.error = start_error;
    return result;
  }
  result.ok = true;
  result.started_new = true;
  return result;
}

FamPlayResult FamCharacterRuntime::play_search(std::string_view phase_key,
                                               std::uint32_t row_index,
                                               const FamPlayRequest& request) {
  std::string name;
  if (manifest_ != nullptr) {
    name = manifest_->chooser.resolve(phase_key, row_index);
  }
  if (name.empty()) {
    name = "DA_FamAnim_Idle_A_00";
  }
  return play(name, request);
}

void FamCharacterRuntime::stop(std::string reason) {
  if (current_ == nullptr) {
    if (state_ != FamPlaybackState::Idle) {
      close_video(false);
      clear_flipbook();
      elapsed_ = 0.0;
      duration_ = 0.0;
      loops_completed_ = 0;
      transition_state(FamPlaybackState::Idle);
    }
    return;
  }
  const FamAnimation* old = current_;
  {
    FamEvent event;
    event.type = FamEventType::AnimationStopped;
    event.animation = old->name;
    event.asset = media_asset_name(*old);
    event.detail = reason;
    event.time_seconds = elapsed_;
    emit(std::move(event));
    if (callbacks_.on_animation_stopped) {
      callbacks_.on_animation_stopped(*old, reason);
    }
  }
  close_video(true);
  clear_flipbook();
  current_ = nullptr;
  elapsed_ = 0.0;
  duration_ = 0.0;
  loops_completed_ = 0;
  front_frame_ = kNoFrame;
  back_frame_ = kNoFrame;
  transition_state(FamPlaybackState::Idle);
}

bool FamCharacterRuntime::pause() {
  if (state_ != FamPlaybackState::Playing) {
    return false;
  }
  if (video_ && video_->isOpen()) {
    video_->pause();
  }
  transition_state(FamPlaybackState::Paused);
  if (current_ != nullptr) {
    FamEvent event;
    event.type = FamEventType::AnimationPaused;
    event.animation = current_->name;
    event.asset = media_asset_name(*current_);
    event.time_seconds = elapsed_;
    emit(std::move(event));
  }
  return true;
}

bool FamCharacterRuntime::resume() {
  if (state_ != FamPlaybackState::Paused) {
    return false;
  }
  if (video_ && video_->isOpen()) {
    video_->play();
  }
  transition_state(FamPlaybackState::Playing);
  if (current_ != nullptr) {
    FamEvent event;
    event.type = FamEventType::AnimationResumed;
    event.animation = current_->name;
    event.asset = media_asset_name(*current_);
    event.time_seconds = elapsed_;
    emit(std::move(event));
  }
  return true;
}

void FamCharacterRuntime::tick(double dt) {
  if (state_ != FamPlaybackState::Playing || current_ == nullptr) {
    return;
  }
  if (!(dt > 0.0) || !std::isfinite(dt)) {
    dt = 0.0;
  }

  if (current_->backend == Backend::Media) {
    if (!video_ || !video_->isOpen()) {
      return;
    }
    const dg::video::UpdateResult update = video_->update(dt);
    duration_ = video_->durationSeconds();
    elapsed_ = video_->positionSeconds();
    if (update.uploadFailed) {
      last_error_ = video_->lastError().empty() ? "video upload failed"
                                                : video_->lastError();
      FamEvent event;
      event.type = FamEventType::MediaUploadFailed;
      event.animation = current_->name;
      event.asset = current_->media_source;
      event.detail = last_error_;
      event.frame_index = update.frameIndex;
      event.time_seconds = update.mediaTimeSeconds;
      emit(std::move(event));
      transition_state(FamPlaybackState::Failed);
      return;
    }
    if (update.looped) {
      const std::uint32_t crossings =
          update.loopsCrossed == 0 ? 1u : update.loopsCrossed;
      for (std::uint32_t i = 0; i < crossings; ++i) {
        ++loops_completed_;
        FamEvent event;
        event.type = FamEventType::AnimationLooped;
        event.animation = current_->name;
        event.asset = current_->media_source;
        event.loop_index = loops_completed_;
        event.frame_index = update.frameIndex;
        event.time_seconds = update.mediaTimeSeconds;
        emit(std::move(event));
        if (callbacks_.on_animation_looped) {
          callbacks_.on_animation_looped(*current_, loops_completed_);
        }
      }
    }
    if (update.framePresented) {
      FamEvent event;
      event.type = FamEventType::VideoFramePresented;
      event.animation = current_->name;
      event.asset = current_->media_source;
      event.frame_index = update.frameIndex;
      event.loop_index = loops_completed_;
      event.time_seconds = update.mediaTimeSeconds;
      emit(std::move(event));
    }
    if (update.ended) {
      duration_ = video_->durationSeconds();
      elapsed_ = duration_;
      transition_state(FamPlaybackState::Completed);
      FamEvent event;
      event.type = FamEventType::AnimationCompleted;
      event.animation = current_->name;
      event.asset = current_->media_source;
      event.frame_index = update.frameIndex;
      event.loop_index = loops_completed_;
      event.time_seconds = duration_;
      emit(std::move(event));
      if (callbacks_.on_animation_completed) {
        callbacks_.on_animation_completed(*current_);
      }
    }
    return;
  }

  // Flipbook playback.
  if (!front_timeline_) {
    return;
  }
  elapsed_ += dt * playback_rate_;
  const double duration =
      duration_ > 0.0 ? duration_ : front_timeline_->duration_seconds();
  if (!(duration > 0.0)) {
    elapsed_ = 0.0;
    transition_state(FamPlaybackState::Completed);
    FamEvent event;
    event.type = FamEventType::AnimationCompleted;
    event.animation = current_->name;
    event.asset = current_->flipbook.front;
    event.frame_index = front_frame_;
    event.time_seconds = 0.0;
    emit(std::move(event));
    if (callbacks_.on_animation_completed) {
      callbacks_.on_animation_completed(*current_);
    }
    return;
  }

  if (elapsed_ + kFamTimeEpsilon >= duration) {
    if (loop_effective_) {
      std::uint32_t wraps = 0;
      while (elapsed_ + kFamTimeEpsilon >= duration && wraps < 1000000u) {
        elapsed_ -= duration;
        if (elapsed_ < 0.0) {
          elapsed_ = 0.0;
        }
        ++wraps;
      }
      for (std::uint32_t i = 0; i < wraps; ++i) {
        ++loops_completed_;
        FamEvent event;
        event.type = FamEventType::AnimationLooped;
        event.animation = current_->name;
        event.asset = current_->flipbook.front;
        event.loop_index = loops_completed_;
        event.time_seconds = elapsed_;
        emit(std::move(event));
        if (callbacks_.on_animation_looped) {
          callbacks_.on_animation_looped(*current_, loops_completed_);
        }
      }
      emit_flipbook_frames();
      return;
    }
    elapsed_ = duration;
    emit_flipbook_frames();
    transition_state(FamPlaybackState::Completed);
    FamEvent event;
    event.type = FamEventType::AnimationCompleted;
    event.animation = current_->name;
    event.asset = current_->flipbook.front;
    event.frame_index = front_frame_;
    event.loop_index = loops_completed_;
    event.time_seconds = duration;
    emit(std::move(event));
    if (callbacks_.on_animation_completed) {
      callbacks_.on_animation_completed(*current_);
    }
    return;
  }

  emit_flipbook_frames();
}

bool FamCharacterRuntime::preload(std::string_view animation_name,
                                  std::string* error) {
  const auto set_error = [this, error](const std::string& message) {
    if (error != nullptr) {
      *error = message;
    }
    last_error_ = message;
    return false;
  };
  if (manifest_ == nullptr) {
    return set_error("Fam manifest is null");
  }
  const FamAnimation* anim = manifest_->find_animation(animation_name);
  if (anim == nullptr) {
    return set_error("unknown Fam animation '" + std::string(animation_name) +
                     "'");
  }
  if (anim->backend == Backend::Flipbook) {
    if (!anim->has_flipbook) {
      return set_error("flipbook animation '" + anim->name +
                       "' has no flipbook reference");
    }
    if (manifest_->find_flipbook(anim->flipbook.front) == nullptr) {
      return set_error("flipbook animation '" + anim->name +
                       "' references missing front flipbook '" +
                       anim->flipbook.front + "'");
    }
    return true;
  }
  if (config_.video_uploader == nullptr) {
    return set_error("media preload requires a video frame uploader");
  }
  const FamMediaSource* media = manifest_->find_media_source(anim->media_source);
  if (media == nullptr) {
    return set_error("animation '" + anim->name +
                     "' references missing media source '" +
                     anim->media_source + "'");
  }
  if (current_ == anim && video_ && video_->isOpen()) {
    return true;
  }
  if (preloaded_video_ && preloaded_name_ == anim->name) {
    return true;
  }
  if (video_ && video_->isOpen()) {
    return set_error(
        "cannot preload while a media video is open (single frame uploader)");
  }
  if (!config_.media_resolver) {
    return set_error("media preload requires a media source resolver");
  }
  if (preloaded_video_) {
    preloaded_video_->close();
    preloaded_video_.reset();
    preloaded_name_.clear();
  }
  std::string resolve_error;
  auto source =
      wrap_resolved_source(config_.media_resolver(*media, &resolve_error));
  if (!source) {
    return set_error("failed to open media source '" + media->name + "': " +
                     (resolve_error.empty() ? "resolver returned null"
                                            : resolve_error));
  }
  auto player = std::make_unique<dg::video::VideoPlayer>();
  dg::video::PlaybackOptions options;
  options.loopCount = 0;
  options.playbackRate = 1.0;
  options.autoplay = false;
  options.audioStallTimeoutSeconds = config_.media_stall_timeout_seconds;
  std::string open_error;
  if (!player->open(std::move(source), media->name, options,
                    config_.video_uploader, nullptr, &open_error)) {
    return set_error("failed to preload media '" + media->name + "': " +
                     open_error);
  }
  const dg::video::UpdateResult update = player->update(0.0);
  if (update.uploadFailed) {
    return set_error("failed to upload preload frame for '" + media->name +
                     "': " + player->lastError());
  }
  preloaded_video_ = std::move(player);
  preloaded_name_ = anim->name;
  return true;
}

void FamCharacterRuntime::clear_preload() {
  if (preloaded_video_) {
    preloaded_video_->close();
    preloaded_video_.reset();
    preloaded_name_.clear();
  }
}

std::unique_ptr<dg::video::VideoPlayer> FamCharacterRuntime::open_media_player(
    std::string_view media_source_name, bool loop, double playback_rate,
    std::string* error) const {
  const auto fail = [error](const std::string& message)
      -> std::unique_ptr<dg::video::VideoPlayer> {
    if (error != nullptr) {
      *error = message;
    }
    return nullptr;
  };
  if (manifest_ == nullptr) {
    return fail("Fam manifest is null");
  }
  const FamMediaSource* media = manifest_->find_media_source(media_source_name);
  if (media == nullptr) {
    return fail("unknown media source '" + std::string(media_source_name) + "'");
  }
  if (config_.video_uploader == nullptr) {
    return fail("media playback requires a video frame uploader");
  }
  if (!config_.media_resolver) {
    return fail("media playback requires a media source resolver");
  }
  double rate = playback_rate;
  if (!(rate > 0.0) || !std::isfinite(rate)) {
    rate = 1.0;
  }
  std::string resolve_error;
  auto source =
      wrap_resolved_source(config_.media_resolver(*media, &resolve_error));
  if (!source) {
    return fail("failed to open media source '" + media->name + "': " +
                (resolve_error.empty() ? "resolver returned null"
                                       : resolve_error));
  }
  auto player = std::make_unique<dg::video::VideoPlayer>();
  dg::video::PlaybackOptions options;
  options.loopCount = loop ? -1 : 0;
  options.playbackRate = rate;
  options.autoplay = false;
  options.audioStallTimeoutSeconds = config_.media_stall_timeout_seconds;
  std::string open_error;
  if (!player->open(std::move(source), media->name, options,
                    config_.video_uploader, nullptr, &open_error)) {
    return fail("failed to open media '" + media->name + "': " + open_error);
  }
  return player;
}

std::string FamCharacterRuntime::current_sprite() const {
  if (!front_timeline_ || front_frame_ == kNoFrame) {
    return {};
  }
  return front_timeline_->sprite_at(front_frame_);
}

std::string FamCharacterRuntime::current_texture() const {
  if (!front_timeline_ || front_frame_ == kNoFrame) {
    return {};
  }
  return front_timeline_->texture_at(front_frame_);
}

double FamCharacterRuntime::current_media_time() const noexcept {
  if (video_ && video_->isOpen()) {
    return video_->positionSeconds();
  }
  return 0.0;
}

std::uint32_t FamCharacterRuntime::current_media_frame() const noexcept {
  if (video_ && video_->isOpen()) {
    return video_->currentFrameIndex();
  }
  return kNoFrame;
}

std::vector<FamEvent> FamCharacterRuntime::take_events() {
  std::vector<FamEvent> out;
  out.swap(events_);
  return out;
}

// ---------------------------------------------------------------------------
// FamSequencePlayer
// ---------------------------------------------------------------------------

FamSequencePlayer::FamSequencePlayer(const FamManifest* manifest)
    : manifest_(manifest) {}

FamSequencePlayer::~FamSequencePlayer() = default;

void FamSequencePlayer::set_callbacks(FamSequenceCallbacks callbacks) {
  callbacks_ = std::move(callbacks);
}

void FamSequencePlayer::set_event_listener(
    std::function<void(const FamEvent&)> listener) {
  event_listener_ = std::move(listener);
}

void FamSequencePlayer::emit(FamEvent event) {
  events_.push_back(event);
  if (event_listener_) {
    event_listener_(event);
  }
  if (callbacks_.on_event) {
    callbacks_.on_event(event);
  }
}

void FamSequencePlayer::transition_state(FamSequenceState next) {
  if (state_ == next) {
    return;
  }
  const FamSequenceState old = state_;
  state_ = next;
  if (callbacks_.on_state_changed) {
    callbacks_.on_state_changed(old, next);
  }
}

bool FamSequencePlayer::validate_step(const FamSequenceStep& step,
                                      std::string* error) const {
  const auto fail = [error](const std::string& message) {
    if (error != nullptr) {
      *error = message;
    }
    return false;
  };
  if (!std::isfinite(step.duration_seconds) || step.duration_seconds < 0.0) {
    return fail("step '" + step.label + "' has invalid duration_seconds");
  }
  switch (step.kind) {
    case FamStepKind::Wait:
      break;
    case FamStepKind::PlayAnimation:
      if (step.animation.empty()) {
        return fail("PlayAnimation step missing animation");
      }
      if (manifest_ == nullptr) {
        return fail("PlayAnimation step requires a manifest");
      }
      if (manifest_->find_animation(step.animation) == nullptr) {
        return fail("PlayAnimation step references unknown animation '" +
                    step.animation + "'");
      }
      break;
    case FamStepKind::PlayFlipbook:
    case FamStepKind::PlayCutIn:
      if (step.flipbook.empty()) {
        return fail("flipbook step missing flipbook name");
      }
      if (manifest_ == nullptr) {
        return fail("flipbook step requires a manifest");
      }
      if (manifest_->find_flipbook(step.flipbook) == nullptr) {
        return fail("flipbook step references unknown flipbook '" +
                    step.flipbook + "'");
      }
      break;
    case FamStepKind::PlaySound:
      if (step.asset.empty()) {
        return fail("PlaySound step missing asset cue");
      }
      break;
    case FamStepKind::FullscreenMovie:
      if (step.asset.empty()) {
        return fail("FullscreenMovie step missing movie asset");
      }
      break;
  }
  return true;
}

bool FamSequencePlayer::start(FamSequence sequence, std::string* error) {
  if (!sequence.valid) {
    if (error != nullptr) {
      *error = sequence.error.empty() ? "invalid sequence" : sequence.error;
    }
    return false;
  }
  if (sequence.steps.empty()) {
    if (error != nullptr) {
      *error = "sequence has no steps";
    }
    return false;
  }
  for (std::size_t i = 0; i < sequence.steps.size(); ++i) {
    std::string step_error;
    if (!validate_step(sequence.steps[i], &step_error)) {
      if (error != nullptr) {
        *error = "step " + std::to_string(i) + ": " + step_error;
      }
      return false;
    }
  }
  if (sequence.loop_forever) {
    bool has_blocking = false;
    for (const FamSequenceStep& step : sequence.steps) {
      if (step.kind == FamStepKind::Wait &&
          step.duration_seconds > kFamTimeEpsilon) {
        has_blocking = true;
      } else if (step.kind == FamStepKind::PlayFlipbook ||
                 step.kind == FamStepKind::PlayCutIn) {
        has_blocking = true;
      } else if (step.kind == FamStepKind::FullscreenMovie && step.wait) {
        has_blocking = true;
      } else if (step.kind == FamStepKind::PlayAnimation && step.wait) {
        has_blocking = true;
      }
      if (has_blocking) {
        break;
      }
    }
    if (!has_blocking) {
      if (error != nullptr) {
        *error = "loop_forever sequence has no blocking step";
      }
      return false;
    }
  }

  if (state_ == FamSequenceState::Running ||
      state_ == FamSequenceState::Paused) {
    interrupt_current("replaced", true);
  }

  sequence_ = std::move(sequence);
  has_sequence_ = true;
  step_index_ = 0;
  step_started_ = false;
  step_blocking_ = false;
  step_timed_ = false;
  step_waits_animation_ = false;
  step_elapsed_ = 0.0;
  step_wait_seconds_ = 0.0;
  sequence_elapsed_ = 0.0;
  laps_completed_ = 0;
  waiting_animation_.clear();
  last_error_.clear();
  flipbook_timeline_.reset();
  flipbook_active_ = false;
  flipbook_is_cutin_ = false;
  flipbook_elapsed_ = 0.0;
  flipbook_wait_seconds_ = 0.0;
  flipbook_frame_ = kNoFrame;
  flipbook_name_.clear();

  transition_state(FamSequenceState::Running);
  {
    FamEvent event;
    event.type = FamEventType::SequenceStarted;
    event.animation = sequence_.name;
    event.time_seconds = 0.0;
    emit(std::move(event));
    if (callbacks_.on_started) {
      callbacks_.on_started(sequence_);
    }
  }
  pump();
  return true;
}

void FamSequencePlayer::interrupt_current(const std::string& reason,
                                          bool emit_interrupt_events) {
  if (state_ != FamSequenceState::Running &&
      state_ != FamSequenceState::Paused) {
    return;
  }
  if (emit_interrupt_events) {
    if (flipbook_active_ && flipbook_is_cutin_) {
      FamEvent event;
      event.type = FamEventType::CutInInterrupted;
      event.animation = sequence_.name;
      event.asset = flipbook_name_;
      event.detail = reason;
      event.step_index = step_index_;
      event.time_seconds = sequence_elapsed_;
      emit(std::move(event));
    }
    {
      FamEvent event;
      event.type = FamEventType::SequenceInterrupted;
      event.animation = sequence_.name;
      event.detail = reason;
      event.step_index = step_index_;
      event.time_seconds = sequence_elapsed_;
      emit(std::move(event));
    }
    if (callbacks_.on_interrupted) {
      callbacks_.on_interrupted(sequence_, reason);
    }
  }
  flipbook_active_ = false;
  flipbook_timeline_.reset();
  flipbook_frame_ = kNoFrame;
  flipbook_name_.clear();
  flipbook_is_cutin_ = false;
  step_started_ = false;
  step_blocking_ = false;
  step_timed_ = false;
  step_waits_animation_ = false;
  waiting_animation_.clear();
  transition_state(FamSequenceState::Interrupted);
}

bool FamSequencePlayer::cancel(std::string reason) {
  if (state_ != FamSequenceState::Running &&
      state_ != FamSequenceState::Paused) {
    return false;
  }
  interrupt_current(reason, true);
  return true;
}

bool FamSequencePlayer::pause() {
  if (state_ != FamSequenceState::Running) {
    return false;
  }
  transition_state(FamSequenceState::Paused);
  return true;
}

bool FamSequencePlayer::resume() {
  if (state_ != FamSequenceState::Paused) {
    return false;
  }
  transition_state(FamSequenceState::Running);
  return true;
}

void FamSequencePlayer::finish_step_inline() {
  const FamSequenceStep& step = sequence_.steps[step_index_];
  {
    FamEvent event;
    event.type = FamEventType::StepCompleted;
    event.animation = sequence_.name;
    event.asset = step.label;
    event.detail = to_string(step.kind);
    event.step_index = step_index_;
    event.time_seconds = sequence_elapsed_;
    emit(std::move(event));
    if (callbacks_.on_step_completed) {
      callbacks_.on_step_completed(sequence_, step_index_, step);
    }
  }
  step_started_ = false;
  step_blocking_ = false;
  step_timed_ = false;
  step_waits_animation_ = false;
  step_wait_seconds_ = 0.0;
  step_elapsed_ = 0.0;
  ++step_index_;
}

bool FamSequencePlayer::finish_lap() {
  ++laps_completed_;
  const bool more =
      sequence_.loop_forever || laps_completed_ <= sequence_.extra_loops;
  if (more) {
    FamEvent event;
    event.type = FamEventType::SequenceLooped;
    event.animation = sequence_.name;
    event.loop_index = laps_completed_;
    event.time_seconds = sequence_elapsed_;
    emit(std::move(event));
    if (callbacks_.on_looped) {
      callbacks_.on_looped(sequence_, laps_completed_);
    }
    step_index_ = 0;
    step_started_ = false;
    step_blocking_ = false;
    return true;
  }
  transition_state(FamSequenceState::Completed);
  {
    FamEvent event;
    event.type = FamEventType::SequenceCompleted;
    event.animation = sequence_.name;
    event.loop_index = laps_completed_ - 1;
    event.time_seconds = sequence_elapsed_;
    emit(std::move(event));
    if (callbacks_.on_completed) {
      callbacks_.on_completed(sequence_);
    }
  }
  return false;
}

void FamSequencePlayer::pump() {
  if (state_ != FamSequenceState::Running) {
    return;
  }
  std::size_t guard = 0;
  const std::size_t max_iterations = sequence_.steps.size() * 8 + 32;
  while (state_ == FamSequenceState::Running && !step_started_) {
    if (step_index_ >= sequence_.steps.size()) {
      if (!finish_lap()) {
        return;
      }
    }
    start_current_step();
    if (++guard > max_iterations) {
      return;
    }
  }
}

void FamSequencePlayer::start_current_step() {
  const FamSequenceStep& step = sequence_.steps[step_index_];
  step_started_ = true;
  step_blocking_ = false;
  step_timed_ = false;
  step_waits_animation_ = false;
  step_elapsed_ = 0.0;
  step_wait_seconds_ = 0.0;
  waiting_animation_.clear();

  {
    FamEvent event;
    event.type = FamEventType::StepStarted;
    event.animation = sequence_.name;
    event.asset = step.label;
    event.detail = to_string(step.kind);
    event.step_index = step_index_;
    event.time_seconds = sequence_elapsed_;
    emit(std::move(event));
    if (callbacks_.on_step_started) {
      callbacks_.on_step_started(sequence_, step_index_, step);
    }
  }

  switch (step.kind) {
    case FamStepKind::Wait: {
      if (step.duration_seconds > kFamTimeEpsilon) {
        step_blocking_ = true;
        step_timed_ = true;
        step_wait_seconds_ = step.duration_seconds;
      } else {
        finish_step_inline();
      }
      break;
    }
    case FamStepKind::PlaySound: {
      FamEvent event;
      event.type = FamEventType::SoundRequested;
      event.animation = sequence_.name;
      event.asset = step.asset;
      event.detail = step.label;
      event.step_index = step_index_;
      event.time_seconds = sequence_elapsed_;
      emit(std::move(event));
      finish_step_inline();
      break;
    }
    case FamStepKind::FullscreenMovie: {
      FamEvent event;
      event.type = FamEventType::FullscreenMovieRequested;
      event.animation = sequence_.name;
      event.asset = step.asset;
      event.detail = step.chroma_key ? "chroma_key=1" : "chroma_key=0";
      event.step_index = step_index_;
      event.time_seconds = sequence_elapsed_;
      emit(std::move(event));
      if (step.wait) {
        double wait = step.duration_seconds;
        if (wait <= 0.0 && manifest_ != nullptr) {
          if (const FamMediaSource* media =
                  manifest_->find_media_source(step.asset)) {
            wait = media->duration_seconds;
          }
        }
        if (wait > kFamTimeEpsilon) {
          step_blocking_ = true;
          step_timed_ = true;
          step_wait_seconds_ = wait;
        } else {
          finish_step_inline();
        }
      } else {
        finish_step_inline();
      }
      break;
    }
    case FamStepKind::PlayAnimation: {
      if (character_ != nullptr) {
        const FamPlayResult play_result =
            character_->play(step.animation, step.play_request);
        if (!play_result.ok) {
          last_error_ = play_result.error;
          const FamAnimation* failed_anim =
              manifest_ != nullptr ? manifest_->find_animation(step.animation)
                                   : nullptr;
          FamEvent failed;
          failed.type = FamEventType::PlaybackFailed;
          failed.animation = step.animation;
          failed.asset = failed_anim != nullptr
                             ? media_asset_name(*failed_anim)
                             : std::string();
          failed.detail = play_result.error;
          failed.step_index = step_index_;
          failed.time_seconds = sequence_elapsed_;
          emit(std::move(failed));
          interrupt_current("play_failed: " + play_result.error, true);
          return;
        }
      }
      if (!step.wait) {
        finish_step_inline();
      } else if (character_ != nullptr) {
        step_blocking_ = true;
        step_waits_animation_ = true;
        waiting_animation_ = step.animation;
      } else {
        double wait = 0.0;
        if (manifest_ != nullptr) {
          if (const FamAnimation* anim =
                  manifest_->find_animation(step.animation)) {
            wait = natural_animation_duration(*anim);
          }
        }
        if (wait > kFamTimeEpsilon) {
          step_blocking_ = true;
          step_timed_ = true;
          step_wait_seconds_ = wait;
        } else {
          finish_step_inline();
        }
      }
      break;
    }
    case FamStepKind::PlayFlipbook:
    case FamStepKind::PlayCutIn: {
      if (manifest_ == nullptr) {
        last_error_ = "manifest unavailable";
        interrupt_current("missing_manifest", true);
        return;
      }
      const FamFlipbook* flipbook = manifest_->find_flipbook(step.flipbook);
      if (flipbook == nullptr) {
        last_error_ = "unknown flipbook '" + step.flipbook + "'";
        interrupt_current("unknown_flipbook", true);
        return;
      }
      flipbook_timeline_ = std::make_unique<FamFlipbookTimeline>(*flipbook);
      flipbook_name_ = step.flipbook;
      flipbook_active_ = true;
      flipbook_is_cutin_ = (step.kind == FamStepKind::PlayCutIn);
      flipbook_elapsed_ = 0.0;
      flipbook_frame_ = kNoFrame;
      flipbook_wait_seconds_ = step.duration_seconds > 0.0
                                   ? step.duration_seconds
                                   : flipbook_timeline_->duration_seconds();
      if (flipbook_is_cutin_) {
        FamEvent event;
        event.type = FamEventType::CutInStarted;
        event.animation = sequence_.name;
        event.asset = flipbook_name_;
        event.detail = step.label;
        event.step_index = step_index_;
        event.time_seconds = sequence_elapsed_;
        emit(std::move(event));
      }
      const std::uint32_t frame0 = flipbook_timeline_->frame_at(0.0);
      if (frame0 != flipbook_frame_) {
        flipbook_frame_ = frame0;
        FamEvent event;
        event.type = FamEventType::FrameChanged;
        event.animation = sequence_.name;
        event.asset = flipbook_name_;
        event.layer = flipbook_is_cutin_ ? "cutin" : "flipbook";
        event.detail = flipbook_timeline_->texture_at(frame0);
        event.frame_index = frame0;
        event.step_index = step_index_;
        event.time_seconds = 0.0;
        emit(std::move(event));
      }
      if (flipbook_wait_seconds_ <= kFamTimeEpsilon) {
        if (flipbook_is_cutin_) {
          FamEvent event;
          event.type = FamEventType::CutInCompleted;
          event.animation = sequence_.name;
          event.asset = flipbook_name_;
          event.step_index = step_index_;
          event.time_seconds = sequence_elapsed_;
          emit(std::move(event));
        }
        flipbook_active_ = false;
        flipbook_timeline_.reset();
        flipbook_frame_ = kNoFrame;
        flipbook_name_.clear();
        flipbook_is_cutin_ = false;
        finish_step_inline();
      } else {
        step_blocking_ = true;
      }
      break;
    }
  }
}

void FamSequencePlayer::tick(double dt) {
  if (state_ != FamSequenceState::Running) {
    return;
  }
  if (!(dt > 0.0) || !std::isfinite(dt)) {
    dt = 0.0;
  }
  sequence_elapsed_ += dt;

  if (step_started_ && step_blocking_) {
    step_elapsed_ += dt;
    if (flipbook_active_ && flipbook_timeline_) {
      flipbook_elapsed_ += dt;
      const std::uint32_t frame =
          flipbook_timeline_->frame_at(flipbook_elapsed_);
      if (frame != flipbook_frame_) {
        flipbook_frame_ = frame;
        FamEvent event;
        event.type = FamEventType::FrameChanged;
        event.animation = sequence_.name;
        event.asset = flipbook_name_;
        event.layer = flipbook_is_cutin_ ? "cutin" : "flipbook";
        event.detail = flipbook_timeline_->texture_at(frame);
        event.frame_index = frame;
        event.step_index = step_index_;
        event.time_seconds = flipbook_elapsed_;
        emit(std::move(event));
      }
      if (step_elapsed_ + kFamTimeEpsilon >= flipbook_wait_seconds_) {
        if (flipbook_is_cutin_) {
          FamEvent event;
          event.type = FamEventType::CutInCompleted;
          event.animation = sequence_.name;
          event.asset = flipbook_name_;
          event.step_index = step_index_;
          event.time_seconds = sequence_elapsed_;
          emit(std::move(event));
        }
        flipbook_active_ = false;
        flipbook_timeline_.reset();
        flipbook_frame_ = kNoFrame;
        flipbook_name_.clear();
        flipbook_is_cutin_ = false;
        finish_step_inline();
      }
    } else if (step_waits_animation_) {
      bool done = false;
      if (character_ == nullptr) {
        done = step_elapsed_ + kFamTimeEpsilon >= step_wait_seconds_;
      } else {
        const FamAnimation* anim = character_->current_animation();
        if (anim == nullptr || anim->name != waiting_animation_) {
          done = true;
        } else {
          const FamPlaybackState character_state = character_->state();
          if (character_state == FamPlaybackState::Completed ||
              character_state == FamPlaybackState::Failed ||
              character_state == FamPlaybackState::Idle) {
            done = true;
          }
        }
      }
      if (done) {
        waiting_animation_.clear();
        finish_step_inline();
      }
    } else if (step_timed_) {
      if (step_elapsed_ + kFamTimeEpsilon >= step_wait_seconds_) {
        finish_step_inline();
      }
    }
  }

  pump();
}

double FamSequencePlayer::natural_animation_duration(
    const FamAnimation& anim) const {
  if (anim.backend == Backend::Flipbook && anim.has_flipbook &&
      manifest_ != nullptr) {
    double duration = 0.0;
    if (const FamFlipbook* front =
            manifest_->find_flipbook(anim.flipbook.front)) {
      duration = std::max(
          duration, front->fps > 0.0
                        ? static_cast<double>(front->num_frames) / front->fps
                        : 0.0);
    }
    if (const FamFlipbook* back =
            manifest_->find_flipbook(anim.flipbook.back)) {
      duration = std::max(
          duration, back->fps > 0.0
                        ? static_cast<double>(back->num_frames) / back->fps
                        : 0.0);
    }
    if (duration > 0.0) {
      return duration;
    }
  }
  return anim.duration_seconds;
}

std::size_t FamSequencePlayer::current_step_index() const noexcept {
  if (!has_sequence_ || step_index_ >= sequence_.steps.size()) {
    return kNoStep;
  }
  return step_index_;
}

const FamSequenceStep* FamSequencePlayer::current_step() const noexcept {
  const std::size_t index = current_step_index();
  if (index == kNoStep) {
    return nullptr;
  }
  return &sequence_.steps[index];
}

std::vector<FamEvent> FamSequencePlayer::take_events() {
  std::vector<FamEvent> out;
  out.swap(events_);
  return out;
}

// ---------------------------------------------------------------------------
// Trick cut-in sequence builder
// ---------------------------------------------------------------------------

FamSequence build_trick_cutin_sequence(const FamManifest& manifest,
                                       const FamTrickCutInRequest& request) {
  FamSequence sequence;
  const FamTrickFlow& flow = manifest.trick;
  sequence.name =
      flow.flow_script.empty() ? "CS_Battle_FamRule_CutIn" : flow.flow_script;
  const auto invalid = [&sequence](const std::string& message) {
    sequence.valid = false;
    sequence.error = message;
    sequence.steps.clear();
    return sequence;
  };

  const bool recovered = request.use_recovered_conditions;
  const bool movie_branch =
      recovered ? fam_trick_cutin_evaluate(request.computed_cutin_category,
                                           request.cutin_condition_op,
                                           request.cutin_condition_rhs)
                : request.cutin_movie_branch;

  // The entry If (BCS_ChobiCondition_FamTrickCutIn) routes:
  //   ThenCommands (movie_branch true): PlayFullscreenMovie only.
  //   ElseCommands (movie_branch false): sound switch, then PlayFamTrickCutIn.
  // Legacy requests validate the cut-in key/sound before the branch and emit
  // the sound step for both branches; recovered requests follow the script
  // exact ordering (no sound switch on the movie branch) and derive the
  // cut-in enum key from the recovered category combiner when not supplied.
  const FamTrickCutInEntry* entry = nullptr;
  std::string effective_key = request.cutin_key;
  std::string sound_cue;
  if (!recovered) {
    if (effective_key.empty()) {
      return invalid(
          "cutin_key is empty (skill items with CutInCategory None do not "
          "trigger a trick cut-in)");
    }
    entry = flow.find_cutin(effective_key);
    if (entry == nullptr) {
      return invalid("unknown FamTrickCutIn enum key '" + effective_key + "'");
    }
    if (entry->flipbook.empty() ||
        manifest.find_flipbook(entry->flipbook) == nullptr) {
      return invalid("cut-in '" + entry->enum_key +
                     "' references missing flipbook '" + entry->flipbook +
                     "'");
    }
    if (manifest.find_animation(flow.trailing_animation) == nullptr) {
      return invalid("trailing animation '" + flow.trailing_animation +
                     "' is not in the manifest");
    }
    if (movie_branch && flow.fullscreen_movie.empty()) {
      return invalid("trick flow has no fullscreen_movie");
    }
    sound_cue = flow.select_sound(effective_key, request.table_level);
    if (sound_cue.empty()) {
      return invalid("no cut-in sound cue selected for '" + effective_key +
                     "'");
    }
  } else {
    if (manifest.find_animation(flow.trailing_animation) == nullptr) {
      return invalid("trailing animation '" + flow.trailing_animation +
                     "' is not in the manifest");
    }
    if (movie_branch) {
      // ThenCommands: fullscreen movie only, no trick flipbook/sound switch.
      if (flow.fullscreen_movie.empty()) {
        return invalid("trick flow has no fullscreen_movie");
      }
    } else {
      const std::string category_key = fam_cutin_key_for_category(
          request.computed_cutin_category);
      if (effective_key.empty()) {
        effective_key = category_key;
      } else if (!category_key.empty() && effective_key != category_key) {
        return invalid("cutin_key '" + effective_key +
                       "' does not match computed FamTrickCutIn category " +
                       std::to_string(request.computed_cutin_category) +
                       " ('" + category_key + "')");
      }
      if (effective_key.empty()) {
        return invalid(
            "cutin_key is empty and computed FamTrickCutIn category " +
            std::to_string(request.computed_cutin_category) +
            " does not map to a cut-in enum key");
      }
      entry = flow.find_cutin(effective_key);
      if (entry == nullptr) {
        return invalid("unknown FamTrickCutIn enum key '" + effective_key +
                       "'");
      }
      if (entry->flipbook.empty() ||
          manifest.find_flipbook(entry->flipbook) == nullptr) {
        return invalid("cut-in '" + entry->enum_key +
                       "' references missing flipbook '" + entry->flipbook +
                       "'");
      }
      sound_cue = flow.select_sound(effective_key, request.table_level);
      if (sound_cue.empty()) {
        return invalid("no cut-in sound cue selected for '" + effective_key +
                       "'");
      }
    }
  }

  // 1. Entry wait (CS_Battle_FamRule_CutIn: the only Wait command, 0.33 s).
  {
    FamSequenceStep step;
    step.kind = FamStepKind::Wait;
    step.label = "entry_wait";
    step.duration_seconds = flow.entry_wait_seconds;
    sequence.steps.push_back(std::move(step));
  }

  // 2. Sound cue switch (ElseCommands of the entry If; legacy requests always
  //    include it).
  if (!recovered || !movie_branch) {
    FamSequenceStep step;
    step.kind = FamStepKind::PlaySound;
    step.label = "cutin_sound";
    step.asset = sound_cue;
    sequence.steps.push_back(std::move(step));
  }

  // 3. Entry If branch: ThenCommands (fullscreen movie, non-waiting) or
  //    ElseCommands (in-scene DA_FamTrickCutIn flipbook cut-in, 1.75 s).
  if (movie_branch) {
    FamSequenceStep step;
    step.kind = FamStepKind::FullscreenMovie;
    step.label = "cutin_movie";
    step.asset = flow.fullscreen_movie;
    step.chroma_key = flow.fullscreen_chroma_key;
    step.wait = flow.fullscreen_wait;
    step.duration_seconds = 0.0;
    sequence.steps.push_back(std::move(step));
  } else {
    FamSequenceStep step;
    step.kind = FamStepKind::PlayCutIn;
    step.label = "cutin_flipbook";
    step.flipbook = entry->flipbook;
    step.asset = entry->enum_key;
    step.wait = true;
    sequence.steps.push_back(std::move(step));
  }

  // 4. Trailing root If on BCS_ChobiCondition_FamTableLevel (Value=4 without
  //    Op): default predicate table_level == trailing_level_value; overridable.
  //    Recovered-condition requests route through fam_table_level_evaluate
  //    (0x144d91720 -> ECBS_CompareOp 0x14448d300).
  bool play_idle = false;
  if (request.trailing_level_predicate) {
    play_idle = request.trailing_level_predicate(request.table_level);
  } else if (request.use_recovered_conditions) {
    const int rhs = request.trailing_level_rhs >= 0
                        ? request.trailing_level_rhs
                        : flow.trailing_level_value;
    play_idle =
        fam_table_level_evaluate(request.table_level, request.trailing_level_op,
                                 rhs);
  } else {
    play_idle = request.table_level == flow.trailing_level_value;
  }
  if (play_idle) {
    FamSequenceStep step;
    step.kind = FamStepKind::PlayAnimation;
    step.label = "trailing_idle_loop";
    step.animation = flow.trailing_animation;
    step.wait = false;
    sequence.steps.push_back(std::move(step));
  }

  sequence.valid = true;
  sequence.error.clear();
  return sequence;
}

}  // namespace dg::gameplay::fam
