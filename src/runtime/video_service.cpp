// Runtime video service implementation (task r21).
//
// Integrates the d11 VideoPlayer/DGFV frame sequencer, s05 host/PS4 backend
// hooks, d04/avsync RendererVideoUploader and the r09/d11 audio clock hooks
// behind a deterministic, headless-testable preload/play/pause/stop/fade API.
#include "runtime/video_service.h"

#include <algorithm>
#include <cmath>
#include <iomanip>
#include <sstream>
#include <utility>

#include "runtime/video_payload_verify.h"

namespace dg::runtime {
namespace {

void setError(std::string* error, const std::string& message) {
  if (error != nullptr) {
    *error = message;
  }
}

bool isValidFadeSeconds(double seconds) {
  return std::isfinite(seconds) && seconds >= 0.0;
}

double clampUnit(double value) {
  if (!(value > 0.0)) {
    return 0.0;
  }
  if (value > 1.0) {
    return 1.0;
  }
  return value;
}

}  // namespace

const char* videoServiceStateName(VideoServiceState state) noexcept {
  switch (state) {
    case VideoServiceState::Idle:
      return "Idle";
    case VideoServiceState::Ready:
      return "Ready";
    case VideoServiceState::Playing:
      return "Playing";
    case VideoServiceState::FadingIn:
      return "FadingIn";
    case VideoServiceState::Paused:
      return "Paused";
    case VideoServiceState::FadingOut:
      return "FadingOut";
    case VideoServiceState::Ended:
      return "Ended";
    case VideoServiceState::Error:
      return "Error";
  }
  return "Unknown";
}

const char* videoBackendKindName(VideoBackendKind kind) noexcept {
  switch (kind) {
    case VideoBackendKind::Auto:
      return "Auto";
    case VideoBackendKind::HostSource:
      return "HostSource";
    case VideoBackendKind::HostDgfv:
      return "HostDgfv";
    case VideoBackendKind::HostDirectory:
      return "HostDirectory";
    case VideoBackendKind::Ps4Decode:
      return "Ps4Decode";
    case VideoBackendKind::Custom:
      return "Custom";
  }
  return "Unknown";
}

const char* audioSyncModeName(AudioSyncMode mode) noexcept {
  switch (mode) {
    case AudioSyncMode::None:
      return "None";
    case AudioSyncMode::AudioMaster:
      return "AudioMaster";
    case AudioSyncMode::HostAudioClock:
      return "HostAudioClock";
    case AudioSyncMode::Ps4AudioOutClock:
      return "Ps4AudioOutClock";
    case AudioSyncMode::External:
      return "External";
  }
  return "Unknown";
}

// ---------------------------------------------------------------------------
// Construction / configuration
// ---------------------------------------------------------------------------
VideoService::VideoService(VideoServiceConfig config)
    : config_(std::move(config)),
      audioMasterClock_(std::make_unique<dg::avsync::AudioMasterClock>(
          config_.audioMasterConfig, config_.audioMasterTimer)),
      audioBridge_(audioMasterClock_.get(),
                   config_.audioSync == AudioSyncMode::AudioMaster),
      ps4AudioClock_(config_.ps4AudioConfig) {
  (void)ps4AudioClock_.configure(config_.ps4AudioConfig, &ps4AudioConfigError_);
  if (config_.uploader != nullptr) {
    activeUploader_ = config_.uploader;
  } else if (config_.renderer != nullptr) {
    ownedUploader_ =
        std::make_unique<dg::avsync::RendererVideoUploader>(config_.renderer);
    activeUploader_ = ownedUploader_.get();
  }
  audioMasterClock_->setPlaybackRate(
      config_.defaultPlayback.playbackRate > 0.0 &&
              std::isfinite(config_.defaultPlayback.playbackRate)
          ? config_.defaultPlayback.playbackRate
          : 1.0);
  audioMasterClock_->setAudioAvailable(false);
  audioBridge_.setEnabled(false);
  hostAudioClock_.setAvailable(false);
  hostAudioClock_.setPlaying(false);
  // The movie audio feeder submits grains to this service's clock (stable
  // address for the lifetime of the service).
  movieAudio_.setClock(&ps4AudioClock_);
}

VideoService::~VideoService() {
  // Detach movie audio first so no audio thread can still hold the PCM source
  // while the player/clocks are torn down.
  movieAudio_.stop();
  // Close the player (notifies the uploader) before the owned renderer
  // uploader / clocks are destroyed.
  player_.close();
  audioMasterClock_->pause();
  audioBridge_.setEnabled(false);
}

bool VideoService::loadManifest(const std::string& manifestPath,
                                ManifestValidationReport* report,
                                std::string* error) {
  PreparedManifest manifest;
  ManifestValidationReport validation;
  std::string manifestError;
  const bool loaded = loadPreparedMovieManifest(
      manifestPath, &manifest, &validation,
      PreparedManifestValidationOptions{}, &manifestError);
  if (report != nullptr) {
    *report = validation;
  }
  if (!loaded) {
    lastError_ = manifestError;
    setError(error, manifestError);
    return false;
  }
  MovieCatalog catalog;
  std::string catalogError;
  if (!MovieCatalog::build(std::move(manifest), &catalog, &catalogError)) {
    lastError_ = catalogError;
    setError(error, catalogError);
    return false;
  }
  setCatalog(std::move(catalog));
  return true;
}

void VideoService::setCatalog(MovieCatalog catalog) {
  if (state_ != VideoServiceState::Idle &&
      state_ != VideoServiceState::Error) {
    (void)stopInternal(false);
  } else {
    player_.close();
    currentMovie_ = nullptr;
    currentPath_ = ResolvedMoviePath{};
    currentKey_.clear();
    currentHasAudio_ = false;
  }
  catalog_ = std::move(catalog);
  lastMovie_ = nullptr;
}

void VideoService::setPathConfig(VideoPathConfig paths) {
  config_.paths = std::move(paths);
}

// ---------------------------------------------------------------------------
// Audio clock hooks
// ---------------------------------------------------------------------------
void VideoService::configureAudioForPreload(
    bool hasAudio, const dg::video::PlaybackOptions& options) {
  activeClock_ = nullptr;

  audioMasterClock_->setPlaybackRate(options.playbackRate);
  audioMasterClock_->reset(0.0);
  audioMasterClock_->setAudioAvailable(false);
  audioBridge_.setEnabled(false);

  hostAudioClock_.reset(0.0);
  hostAudioClock_.setAvailable(false);
  hostAudioClock_.setPlaying(false);

  ps4AudioClock_.setPlaying(false);
  ps4AudioClock_.markUnavailable("not anchored");

  switch (config_.audioSync) {
    case AudioSyncMode::None:
      break;
    case AudioSyncMode::AudioMaster:
      audioMasterClock_->setAudioAvailable(hasAudio && audioAvailable_);
      audioMasterClock_->setPlaybackRate(options.playbackRate);
      // Bridge stays enabled for audio-bearing movies even when runtime audio
      // availability is toggled later via setAudioAvailable(); the master
      // clock's audioAvailable flag controls availability().
      audioBridge_.setEnabled(hasAudio);
      activeClock_ = &audioBridge_;
      break;
    case AudioSyncMode::HostAudioClock:
      hostAudioClock_.setAvailable(hasAudio && audioAvailable_);
      hostAudioClock_.setPlaying(false);
      activeClock_ = &hostAudioClock_;
      break;
    case AudioSyncMode::Ps4AudioOutClock:
      ps4AudioClock_.resetStats();
      if (hasAudio && audioAvailable_) {
        (void)ps4AudioClock_.anchor(0.0);
      } else if (!hasAudio) {
        ps4AudioClock_.markUnavailable("movie has no audio track");
      } else {
        ps4AudioClock_.markUnavailable("audio unavailable at preload");
      }
      activeClock_ = &ps4AudioClock_;
      break;
    case AudioSyncMode::External:
      if (hasAudio) {
        activeClock_ = config_.externalAudioClock;
      }
      break;
  }
}

void VideoService::startAudioClock() {
  switch (config_.audioSync) {
    case AudioSyncMode::None:
      break;
    case AudioSyncMode::AudioMaster:
      audioMasterClock_->setPlaybackRate(player_.options().playbackRate);
      if (!audioMasterClock_->isRunning()) {
        audioMasterClock_->play();
      }
      break;
    case AudioSyncMode::HostAudioClock:
      hostAudioClock_.setAvailable(currentHasAudio_ && audioAvailable_);
      hostAudioClock_.setPlaying(currentHasAudio_ && audioAvailable_);
      break;
    case AudioSyncMode::Ps4AudioOutClock:
      if (currentHasAudio_ && audioAvailable_) {
        if (!ps4AudioClock_.available()) {
          (void)ps4AudioClock_.anchor(player_.positionSeconds());
        }
        ps4AudioClock_.setPlaying(true);
      } else {
        ps4AudioClock_.setPlaying(false);
      }
      break;
    case AudioSyncMode::External:
      // The caller owns isPlaying()/mediaTimeSeconds() for the external clock.
      break;
  }
}

void VideoService::pauseAudioClock() {
  switch (config_.audioSync) {
    case AudioSyncMode::None:
      break;
    case AudioSyncMode::AudioMaster:
      audioMasterClock_->pause();
      break;
    case AudioSyncMode::HostAudioClock:
      hostAudioClock_.setPlaying(false);
      break;
    case AudioSyncMode::Ps4AudioOutClock:
      ps4AudioClock_.setPlaying(false);
      break;
    case AudioSyncMode::External:
      break;
  }
}

// ---------------------------------------------------------------------------
// Backend selection / lifecycle helpers
// ---------------------------------------------------------------------------
std::unique_ptr<dg::video::VideoSource> VideoService::createSource(
    const PreparedMovieInfo& movie, const ResolvedMoviePath& resolved,
    std::string* error) {
  const std::string uri = resolved.filesystemPath;
  VideoBackendKind kind = config_.backend;
  if (kind == VideoBackendKind::Auto) {
    if (config_.sourceFactory) {
      kind = VideoBackendKind::Custom;
    } else {
#if defined(__ORBIS__) || defined(__PS4__) || defined(DG_TARGET_PS4)
      kind = VideoBackendKind::Ps4Decode;
#else
      kind = VideoBackendKind::HostSource;
#endif
    }
  }

  switch (kind) {
    case VideoBackendKind::Auto:
      break;  // resolved above
    case VideoBackendKind::HostSource:
      return dg::video::openHostSource(uri, config_.hostHints, error);
    case VideoBackendKind::HostDgfv:
      return dg::video::openDgfvFileSource(uri, error);
    case VideoBackendKind::HostDirectory:
      return dg::video::openHostDirectorySource(uri, config_.hostHints,
                                                error);
    case VideoBackendKind::Ps4Decode: {
      dg::video::Ps4DecoderConfig decoderConfig = config_.ps4Decoder;
      decoderConfig.streamUri = uri;
      std::unique_ptr<dg::video::Ps4VideoDecodeHook> hook;
      if (config_.ps4HookFactory) {
        hook = config_.ps4HookFactory();
      } else {
        hook = dg::video::createPs4VideoDecodeHook();
      }
      if (!hook) {
        setError(error,
                 "video preload failed: PS4 decode hook factory returned null");
        return nullptr;
      }
      return dg::video::createPs4VideoDecodeSource(std::move(hook),
                                                   decoderConfig);
    }
    case VideoBackendKind::Custom:
      if (!config_.sourceFactory) {
        setError(error,
                 "video preload failed: Custom backend requires "
                 "VideoServiceConfig::sourceFactory");
        return nullptr;
      }
      {
        std::string factoryError;
        std::unique_ptr<dg::video::VideoSource> source =
            config_.sourceFactory(movie, resolved, &factoryError);
        if (!source) {
          setError(error, factoryError.empty()
                              ? std::string("video preload failed: custom "
                                            "sourceFactory returned null")
                              : "video preload failed: " + factoryError);
        }
        return source;
      }
  }
  setError(error, "video preload failed: unsupported backend kind");
  return nullptr;
}

void VideoService::closePlayerAndAudio() { (void)stopInternal(false); }

bool VideoService::stopInternal(bool explicitCall) {
  const bool wasActive = state_ != VideoServiceState::Idle &&
                         state_ != VideoServiceState::Error;
  movieAudio_.stop();
  player_.close();
  audioMasterClock_->pause();
  audioBridge_.setEnabled(false);
  hostAudioClock_.setAvailable(false);
  hostAudioClock_.setPlaying(false);
  ps4AudioClock_.setPlaying(false);
  ps4AudioClock_.markUnavailable("movie stopped");
  activeClock_ = nullptr;

  state_ = VideoServiceState::Idle;
  opacity_ = 0.0;
  fadeFromOpacity_ = 0.0;
  fadeElapsedSeconds_ = 0.0;
  fadeDurationSeconds_ = 0.0;
  fadeStopAfter_ = true;
  currentHasAudio_ = false;
  endReported_ = false;
  currentMovie_ = nullptr;
  currentPath_ = ResolvedMoviePath{};
  currentKey_.clear();
  lastError_.clear();
  if (explicitCall && wasActive) {
    ++stats_.stopCalls;
  }
  return wasActive;
}

void VideoService::enterError(const std::string& message, std::string* error) {
  ++stats_.preloadFailures;
  (void)stopInternal(false);
  state_ = VideoServiceState::Error;
  lastError_ = message;
  setError(error, message);
}

bool VideoService::preload(std::string_view movieKey,
                           std::string* error) {
  return preloadImpl(movieKey, config_.defaultPlayback, error);
}

bool VideoService::preload(std::string_view movieKey,
                           const dg::video::PlaybackOptions& options,
                           std::string* error) {
  return preloadImpl(movieKey, options, error);
}

bool VideoService::preloadImpl(std::string_view movieKey,
                               const dg::video::PlaybackOptions& options,
                               std::string* error) {
  ++stats_.preloads;
  // Always close the previously loaded movie first (releases its texture and
  // stops the audio clock hook) so a failed preload never leaves stale state.
  closePlayerAndAudio();

  const auto fail = [this, error](const std::string& message) {
    enterError(message, error);
    return false;
  };

  if (activeUploader_ == nullptr) {
    return fail("video preload failed: no frame uploader or renderer configured");
  }
  if (ownedUploader_ && config_.renderer != nullptr &&
      !config_.renderer->isInitialized()) {
    return fail("video preload failed: renderer is not initialized");
  }
  if (catalog_.empty()) {
    return fail("video preload failed: no prepared movie catalog loaded");
  }
  if (config_.audioSync == AudioSyncMode::Ps4AudioOutClock &&
      !ps4AudioConfigError_.empty()) {
    return fail("video preload failed: invalid PS4 audio clock config: " +
                ps4AudioConfigError_);
  }
  if (config_.audioSync == AudioSyncMode::External &&
      config_.externalAudioClock == nullptr) {
    return fail("video preload failed: External audio sync mode requires "
                "config.externalAudioClock");
  }
  if (config_.movieAudioEnabled &&
      config_.audioSync != AudioSyncMode::Ps4AudioOutClock) {
    return fail("video preload failed: movieAudioEnabled requires "
                "AudioSyncMode::Ps4AudioOutClock");
  }
  if (!(options.playbackRate > 0.0) || !std::isfinite(options.playbackRate)) {
    return fail("video preload failed: playbackRate must be finite and > 0");
  }
  if (!std::isfinite(options.audioStallTimeoutSeconds)) {
    return fail(
        "video preload failed: audioStallTimeoutSeconds must be finite");
  }

  const std::string key(movieKey);
  const PreparedMovieInfo* movie = catalog_.find(movieKey);
  if (movie == nullptr) {
    return fail("video preload failed: movie key not found: '" + key + "'");
  }
  const ResolvedMoviePath resolved =
      resolvePreparedMoviePath(*movie, config_.paths);
  if (!resolved.ok) {
    return fail("video preload failed: " + resolved.error + " ['" + key +
                "']");
  }

  // fix05 agent-1: fail closed before any source/audio/player state is
  // created when the staged payload disagrees with its manifest record (for
  // example uniform720 payloads paired with the action-policy manifest, a
  // truncated file or a tampered SHA-256). Catches the metadata the runtime
  // otherwise trusts (dimensions, frames, fps, duration, audio, profile/level).
  if (config_.verifyPayload) {
    PayloadVerifyOptions verifyOptions;
    verifyOptions.verifySha256 = config_.verifyPayloadSha256;
    verifyOptions.requireIsoBmff = config_.verifyPayloadRequireIsoBmff;
    verifyOptions.fpsTolerance = config_.verifyPayloadFpsTolerance;
    verifyOptions.durationToleranceSeconds =
        config_.verifyPayloadDurationToleranceSeconds;
    const PayloadVerifyResult verification = verifyPreparedMoviePayload(
        *movie, resolved.filesystemPath, verifyOptions);
    if (!verification.ok) {
      return fail("video preload failed: payload verification failed for '" +
                  movie->filename + "' [" + movie->outputRelpath + ", key '" +
                  key + "']: " + verification.describe());
    }
  }

  std::string sourceError;
  std::unique_ptr<dg::video::VideoSource> source =
      createSource(*movie, resolved, &sourceError);
  if (!source) {
    std::string message =
        sourceError.empty() ? std::string("could not create video source")
                            : sourceError;
    if (message.rfind("video preload failed", 0) != 0) {
      message = "video preload failed: " + message;
    }
    return fail(message);
  }

  // The service owns playback start: preload always leaves the d11 player
  // paused at t=0 regardless of PlaybackOptions::autoplay.
  dg::video::PlaybackOptions effective = options;
  effective.autoplay = false;

  const bool hasAudio = movie->output.hasAudio;
  configureAudioForPreload(hasAudio, effective);

  const std::string uri = resolved.filesystemPath;
  std::string openError;
  if (!player_.open(std::move(source), uri, effective, activeUploader_,
                    activeClock_, &openError)) {
    return fail("video preload failed: " + openError);
  }

  // fix05 agent-43: open the movie's AAC-LC audio track for the real audio
  // callback path. Fail closed with the decoder diagnostic if a track that
  // the manifest declares as audio-bearing cannot be decoded (no silent
  // fallback pretending audio works).
  if (hasAudio && config_.movieAudioEnabled) {
    std::string audioError;
    if (!movieAudio_.prepare(resolved.filesystemPath, &audioError)) {
      return fail("video preload failed: " +
                  (audioError.empty()
                       ? std::string("movie audio prepare failed")
                       : audioError));
    }
  }

  currentMovie_ = movie;
  currentPath_ = resolved;
  currentKey_ = key;
  currentHasAudio_ = hasAudio;
  endReported_ = false;

  // Upload frame 0 while paused so the renderer texture exists in Ready.
  const dg::video::UpdateResult first = player_.update(0.0);
  if (first.uploadFailed) {
    return fail("video preload failed: initial frame upload failed: " +
                player_.lastError());
  }
  if (!first.framePresented) {
    return fail("video preload failed: initial frame was not presented");
  }
  ++stats_.framesPresented;
  stats_.lastFrameIndex = first.frameIndex;

  state_ = VideoServiceState::Ready;
  lastMovie_ = movie;
  opacity_ = 0.0;
  fadeFromOpacity_ = 0.0;
  fadeElapsedSeconds_ = 0.0;
  fadeDurationSeconds_ = 0.0;
  fadeStopAfter_ = true;
  lastError_.clear();
  return true;
}

// ---------------------------------------------------------------------------
// Playback controls
// ---------------------------------------------------------------------------
bool VideoService::play(double fadeInSeconds) {
  if (state_ == VideoServiceState::Idle ||
      state_ == VideoServiceState::Error) {
    // No loaded movie: no-op failure must not clobber the last real error
    // (stop() clears lastError_ so an Idle report stays clean).
    return false;
  }
  double fade = fadeInSeconds;
  if (fade == -1.0) {
    fade = config_.defaultFadeInSeconds;
  }
  if (!isValidFadeSeconds(fade)) {
    lastError_ = "play failed: fadeInSeconds must be finite and >= 0";
    return false;
  }
  if (!player_.isOpen()) {
    lastError_ = "play failed: player is not open";
    return false;
  }

  const VideoServiceState previousState = state_;
  if (previousState == VideoServiceState::Ready ||
      previousState == VideoServiceState::Ended) {
    // First start or replay after Ended: position the PCM source while the
    // device clock is still paused so the first grain after startAudioClock()
    // carries the right PCM (frame 0 after Ended, the current/seeked position
    // from Ready). Resuming from Paused must NOT restart the source: it stayed
    // at the exact cursor because the paused clock gated grain rendering.
    if (currentHasAudio_ && config_.movieAudioEnabled &&
        movieAudio_.isPrepared()) {
      const double audioStart =
          previousState == VideoServiceState::Ended
              ? 0.0
              : player_.positionSeconds();
      std::string audioError;
      if (!movieAudio_.start(audioStart, &audioError)) {
        lastError_ = "play failed: " +
                     (audioError.empty()
                          ? std::string("movie audio start failed")
                          : audioError);
        return false;
      }
    }
  }
  ++stats_.playCalls;
  // d11 play() restarts from t=0 with a fresh loop allowance when Ended and
  // notifies the audio clock via onSeek(0).
  player_.play();
  startAudioClock();
  endReported_ = false;

  if (fade > 0.0) {
    fadeFromOpacity_ = 0.0;
    opacity_ = 0.0;
    fadeElapsedSeconds_ = 0.0;
    fadeDurationSeconds_ = fade;
    fadeStopAfter_ = false;
    state_ = VideoServiceState::FadingIn;
    ++stats_.fadeInStarts;
  } else {
    fadeFromOpacity_ = 0.0;
    opacity_ = 1.0;
    fadeElapsedSeconds_ = 0.0;
    fadeDurationSeconds_ = 0.0;
    fadeStopAfter_ = true;
    state_ = VideoServiceState::Playing;
  }
  lastError_.clear();
  return true;
}

bool VideoService::pause() {
  if (state_ == VideoServiceState::Idle ||
      state_ == VideoServiceState::Error ||
      state_ == VideoServiceState::Ready ||
      state_ == VideoServiceState::Ended) {
    return false;
  }
  ++stats_.pauseCalls;
  if (state_ == VideoServiceState::Paused) {
    return true;
  }
  player_.pause();
  pauseAudioClock();
  fadeFromOpacity_ = 0.0;
  fadeElapsedSeconds_ = 0.0;
  fadeDurationSeconds_ = 0.0;
  fadeStopAfter_ = true;
  opacity_ = 1.0;
  if (player_.state() == dg::video::PlaybackState::Ended) {
    state_ = VideoServiceState::Ended;
  } else {
    state_ = VideoServiceState::Paused;
  }
  return true;
}

bool VideoService::stop() {
  if (state_ == VideoServiceState::Idle ||
      state_ == VideoServiceState::Error) {
    return false;
  }
  return stopInternal(true);
}

bool VideoService::fadeOut(double seconds, bool stopAfter) {
  if (state_ == VideoServiceState::Idle ||
      state_ == VideoServiceState::Error ||
      state_ == VideoServiceState::Ended) {
    return false;
  }
  if (!isValidFadeSeconds(seconds)) {
    lastError_ = "fadeOut failed: seconds must be finite and >= 0";
    return false;
  }
  if (state_ != VideoServiceState::FadingOut) {
    ++stats_.fadeOutStarts;
  }
  fadeStopAfter_ = stopAfter;

  if (seconds == 0.0) {
    opacity_ = 0.0;
    fadeFromOpacity_ = 0.0;
    fadeElapsedSeconds_ = 0.0;
    fadeDurationSeconds_ = 0.0;
    ++stats_.fadeOutCompletes;
    if (stopAfter) {
      (void)stopInternal(false);
      ++stats_.stoppedAfterFadeOuts;
    } else {
      switch (player_.state()) {
        case dg::video::PlaybackState::Playing:
          state_ = VideoServiceState::Playing;
          break;
        case dg::video::PlaybackState::Paused:
          state_ = VideoServiceState::Paused;
          break;
        case dg::video::PlaybackState::Ended:
          state_ = VideoServiceState::Ended;
          break;
        case dg::video::PlaybackState::Closed:
          state_ = VideoServiceState::Idle;
          break;
      }
      opacity_ = 0.0;
    }
    return true;
  }

  fadeFromOpacity_ = opacity_;
  fadeElapsedSeconds_ = 0.0;
  fadeDurationSeconds_ = seconds;
  state_ = VideoServiceState::FadingOut;
  return true;
}

bool VideoService::seek(double seconds) {
  if (state_ == VideoServiceState::Idle ||
      state_ == VideoServiceState::Error || !player_.isOpen()) {
    return false;
  }
  if (!std::isfinite(seconds)) {
    lastError_ = "seek failed: seconds must be finite";
    return false;
  }
  const bool fromEnded = state_ == VideoServiceState::Ended;
  const double clamped =
      std::min(std::max(seconds, 0.0), player_.durationSeconds());
  // Reposition the decoded movie audio before player_.seek() resets the PTS
  // clock (onSeek) so the audio thread cannot mix old-position PCM into the
  // new clock epoch. The feeder lock waits out an in-flight grain.
  if (currentHasAudio_ && config_.movieAudioEnabled &&
      movieAudio_.isPrepared()) {
    std::string audioError;
    if (!movieAudio_.seek(clamped, &audioError)) {
      lastError_ = "seek failed: " +
                   (audioError.empty()
                        ? std::string("movie audio seek failed")
                        : audioError);
      return false;
    }
  }
  if (!player_.seek(seconds)) {
    lastError_ = player_.lastError();
    return false;
  }
  if (config_.movieAudioEnabled && movieAudio_.isPrepared()) {
    // Together with player_.seek() -> clock.onSeek(): drop pending underrun
    // repayment for the new epoch.
    movieAudio_.clearRepayment();
  }
  ++stats_.seeks;
  if (fromEnded) {
    // d11 seek out of Ended returns to Paused and uploads the target frame on
    // the next update() (including a paused update with dt = 0).
    state_ = VideoServiceState::Paused;
    opacity_ = 1.0;
    fadeFromOpacity_ = 0.0;
    fadeElapsedSeconds_ = 0.0;
    fadeDurationSeconds_ = 0.0;
    fadeStopAfter_ = true;
    endReported_ = false;
    pauseAudioClock();
  }
  lastError_.clear();
  return true;
}

bool VideoService::setLooping(bool enabled) {
  if (state_ == VideoServiceState::Idle ||
      state_ == VideoServiceState::Error) {
    return false;
  }
  player_.setLooping(enabled);
  return true;
}

bool VideoService::setLoopCount(int loopCount) {
  if (state_ == VideoServiceState::Idle ||
      state_ == VideoServiceState::Error) {
    return false;
  }
  player_.setLoopCount(loopCount);
  return true;
}

bool VideoService::setPlaybackRate(double rate) {
  if (state_ == VideoServiceState::Idle ||
      state_ == VideoServiceState::Error) {
    return false;
  }
  if (!player_.setPlaybackRate(rate)) {
    lastError_ = player_.lastError();
    return false;
  }
  audioMasterClock_->setPlaybackRate(rate);
  return true;
}

bool VideoService::setAudioAvailable(bool available) {
  audioAvailable_ = available;
  if (state_ == VideoServiceState::Idle ||
      state_ == VideoServiceState::Error) {
    return true;
  }
  switch (config_.audioSync) {
    case AudioSyncMode::None:
      break;
    case AudioSyncMode::AudioMaster:
      audioMasterClock_->setAudioAvailable(currentHasAudio_ && available);
      break;
    case AudioSyncMode::HostAudioClock:
      hostAudioClock_.setAvailable(currentHasAudio_ && available);
      hostAudioClock_.setPlaying(player_.isPlaying() && currentHasAudio_ &&
                                 available);
      break;
    case AudioSyncMode::Ps4AudioOutClock:
      if (available && currentHasAudio_) {
        if (!ps4AudioClock_.available()) {
          (void)ps4AudioClock_.anchor(player_.positionSeconds());
        }
        ps4AudioClock_.setPlaying(player_.isPlaying());
      } else {
        ps4AudioClock_.setPlaying(false);
        ps4AudioClock_.markUnavailable(
            currentHasAudio_ ? "audio unavailable at runtime"
                             : "movie has no audio track");
      }
      break;
    case AudioSyncMode::External:
      // Caller owns the external clock; the flag is recorded for the next
      // preload only.
      break;
  }
  return true;
}

// ---------------------------------------------------------------------------
// Per-frame update
// ---------------------------------------------------------------------------
void VideoService::finishFadeIn() {
  opacity_ = 1.0;
  fadeFromOpacity_ = 0.0;
  fadeElapsedSeconds_ = 0.0;
  fadeDurationSeconds_ = 0.0;
  fadeStopAfter_ = true;
  if (state_ == VideoServiceState::FadingIn) {
    state_ = VideoServiceState::Playing;
  }
  ++stats_.fadeInCompletes;
}

bool VideoService::finishFadeOut(bool& stopped) {
  stopped = false;
  opacity_ = 0.0;
  fadeFromOpacity_ = 0.0;
  fadeElapsedSeconds_ = 0.0;
  fadeDurationSeconds_ = 0.0;
  ++stats_.fadeOutCompletes;
  const bool stopAfter = fadeStopAfter_;
  fadeStopAfter_ = true;
  if (stopAfter) {
    (void)stopInternal(false);
    ++stats_.stoppedAfterFadeOuts;
    stopped = true;
    return true;
  }
  switch (player_.state()) {
    case dg::video::PlaybackState::Playing:
      state_ = VideoServiceState::Playing;
      break;
    case dg::video::PlaybackState::Paused:
      state_ = VideoServiceState::Paused;
      break;
    case dg::video::PlaybackState::Ended:
      state_ = VideoServiceState::Ended;
      break;
    case dg::video::PlaybackState::Closed:
      state_ = VideoServiceState::Idle;
      break;
  }
  opacity_ = 0.0;
  return true;
}

VideoServiceUpdateResult VideoService::update(double deltaSeconds) {
  VideoServiceUpdateResult result;
  result.previousState = state_;
  result.state = state_;
  ++stats_.updates;

  double step = deltaSeconds;
  if (!std::isfinite(step)) {
    step = 0.0;
  } else if (step < 0.0) {
    step = 0.0;
  }

  if (state_ == VideoServiceState::Idle ||
      state_ == VideoServiceState::Error) {
    result.opacity = opacity_;
    result.frameIndex = dg::video::VideoPlayer::kInvalidFrame;
    result.textureId = textureId();
    return result;
  }

  ++stats_.activeUpdates;
  result.active = true;

  // 1. r09 audio master clock interpolation/fallback update.
  if (config_.audioSync == AudioSyncMode::AudioMaster && audioMasterClock_ &&
      config_.advanceAudioMasterInUpdate) {
    (void)audioMasterClock_->update();
    ++stats_.audioMasterUpdates;
  }

  // 2. d11 VideoPlayer frame sequencing / upload.
  const bool playerWasPlaying = player_.isPlaying();
  const double playerDt =
      (player_.state() == dg::video::PlaybackState::Playing) ? step : 0.0;
  const dg::video::UpdateResult upd = player_.update(playerDt);
  result.player = upd;
  if (upd.framePresented) {
    ++stats_.framesPresented;
    stats_.lastFrameIndex = upd.frameIndex;
    result.framePresented = true;
  }
  if (upd.uploadFailed) {
    ++stats_.uploadFailures;
    lastError_ = player_.lastError();
  }
  if (upd.droppedFrames > 0) {
    stats_.framesDropped += upd.droppedFrames;
  }
  if (upd.loopsCrossed > 0) {
    stats_.loops += upd.loopsCrossed;
  }
  if (upd.clockSource == dg::video::ClockSource::Audio) {
    ++stats_.audioDrivenUpdates;
  } else if (upd.clockSource == dg::video::ClockSource::Wall) {
    ++stats_.wallDrivenUpdates;
  } else if (upd.clockSource == dg::video::ClockSource::None &&
             playerWasPlaying) {
    ++stats_.audioFallbackUpdates;
  }
  const double playerPosition = player_.positionSeconds();
  const double playerDuration = player_.durationSeconds();

  // 2b. Loop wrap: restart the movie audio source at the loop head while the
  // device clock timeline stays monotonic (VideoPlayer computes the lap from
  // the unwrapped audio master time). Not needed when this update ends
  // playback; play() from Ended restarts the source at t=0 itself.
  //
  // The audio clock timeline keeps running across laps, so the player's
  // clip-local time on the wrap tick is (masterTime - lap * duration), i.e.
  // the small overshoot epsilon past the loop boundary. The PCM source must
  // restart at that same local position (not at 0), matching the frames the
  // video skips at the head of the new lap; restarting at 0 kept audio behind
  // video by epsilon for the whole lap. Underrun debt accumulated at the end
  // of the previous lap (tail silence when audio is shorter than video) is
  // also cleared here: it belongs to the old lap and must not make the feeder
  // drop frames at the head of the new lap.
  if (upd.loopsCrossed > 0 && !upd.ended && currentHasAudio_ &&
      config_.movieAudioEnabled && movieAudio_.isPrepared()) {
    const double loopPosition = player_.positionSeconds();
    std::string audioError;
    if (!movieAudio_.start(loopPosition, &audioError)) {
      lastError_ = "loop restart failed: " +
                   (audioError.empty()
                        ? std::string("movie audio restart failed")
                        : audioError);
    } else {
      ps4AudioClock_.clearDebt();
      movieAudio_.clearRepayment();
    }
  }

  // 3. Fade envelope (real-time seconds, independent of playback rate).
  if (state_ == VideoServiceState::FadingIn) {
    fadeElapsedSeconds_ += step;
    if (fadeDurationSeconds_ <= 0.0 ||
        fadeElapsedSeconds_ + 1e-9 >= fadeDurationSeconds_) {
      finishFadeIn();
      result.fadeInCompleted = true;
    } else {
      double t = fadeElapsedSeconds_ / fadeDurationSeconds_;
      if (t < 0.0) {
        t = 0.0;
      } else if (t > 1.0) {
        t = 1.0;
      }
      opacity_ = clampUnit(fadeFromOpacity_ +
                           (1.0 - fadeFromOpacity_) * t);
    }
  } else if (state_ == VideoServiceState::FadingOut) {
    fadeElapsedSeconds_ += step;
    if (fadeDurationSeconds_ <= 0.0 ||
        fadeElapsedSeconds_ + 1e-9 >= fadeDurationSeconds_) {
      bool stopped = false;
      (void)finishFadeOut(stopped);
      result.fadeOutCompleted = true;
      result.stoppedAfterFadeOut = stopped;
    } else {
      double t = fadeElapsedSeconds_ / fadeDurationSeconds_;
      if (t < 0.0) {
        t = 0.0;
      } else if (t > 1.0) {
        t = 1.0;
      }
      opacity_ = clampUnit(fadeFromOpacity_ * (1.0 - t));
    }
  }

  // 4. End-of-stream detection.
  if (state_ != VideoServiceState::Idle &&
      player_.state() == dg::video::PlaybackState::Ended && !endReported_) {
    endReported_ = true;
    pauseAudioClock();
    ++stats_.ends;
    result.ended = true;
    if (state_ == VideoServiceState::Playing ||
        state_ == VideoServiceState::FadingIn) {
      // A fade-in cut short by the end holds the final frame at full opacity.
      state_ = VideoServiceState::Ended;
      opacity_ = 1.0;
      fadeFromOpacity_ = 0.0;
      fadeElapsedSeconds_ = 0.0;
      fadeDurationSeconds_ = 0.0;
      fadeStopAfter_ = true;
    }
  }

  result.state = state_;
  result.stateChanged = result.state != result.previousState;
  result.opacity = opacity_;
  result.positionSeconds =
      player_.isOpen() ? player_.positionSeconds() : playerPosition;
  result.durationSeconds =
      player_.isOpen() ? player_.durationSeconds() : playerDuration;
  result.frameIndex = upd.frameIndex != dg::video::VideoPlayer::kInvalidFrame
                          ? upd.frameIndex
                          : player_.currentFrameIndex();
  result.textureId = textureId();
  return result;
}

// ---------------------------------------------------------------------------
// Accessors
// ---------------------------------------------------------------------------
bool VideoService::isActive() const noexcept {
  return state_ != VideoServiceState::Idle &&
         state_ != VideoServiceState::Error;
}

bool VideoService::isPlaying() const noexcept {
  return isActive() && player_.isPlaying();
}

bool VideoService::isFading() const noexcept {
  return state_ == VideoServiceState::FadingIn ||
         state_ == VideoServiceState::FadingOut;
}

double VideoService::positionSeconds() const noexcept {
  return player_.positionSeconds();
}

double VideoService::durationSeconds() const noexcept {
  return player_.durationSeconds();
}

uint32_t VideoService::currentFrameIndex() const noexcept {
  return player_.currentFrameIndex();
}

const dg::video::VideoInfo& VideoService::videoInfo() const noexcept {
  return player_.info();
}

const dg::video::PlaybackStats& VideoService::playbackStats() const noexcept {
  return player_.stats();
}

const dg::video::PlaybackOptions& VideoService::playbackOptions()
    const noexcept {
  return player_.options();
}

const std::string& VideoService::currentUri() const noexcept {
  return player_.uri();
}

dg::render::TextureId VideoService::textureId() const noexcept {
  if (ownedUploader_) {
    return ownedUploader_->textureId();
  }
  return dg::render::kInvalidTexture;
}

std::string VideoService::makeReport() const {
  std::ostringstream out;
  out << std::fixed << std::setprecision(6);
  out << "state=" << videoServiceStateName(state_) << "\n";
  out << "active=" << (isActive() ? "true" : "false") << "\n";
  out << "playing=" << (isPlaying() ? "true" : "false") << "\n";
  out << "fading=" << (isFading() ? "true" : "false") << "\n";
  out << "opacity=" << opacity_ << "\n";
  out << "movie_key=" << currentKey_ << "\n";
  out << "movie_index="
      << (currentMovie_ != nullptr ? std::to_string(currentMovie_->index)
                                   : std::string("none"))
      << "\n";
  out << "movie_filename="
      << (currentMovie_ != nullptr ? currentMovie_->filename : std::string())
      << "\n";
  out << "movie_category="
      << (currentMovie_ != nullptr ? currentMovie_->category : std::string())
      << "\n";
  out << "movie_logical_id="
      << (currentMovie_ != nullptr ? currentMovie_->logicalId : std::string())
      << "\n";
  out << "movie_output_relpath="
      << (currentMovie_ != nullptr ? currentMovie_->outputRelpath
                                   : std::string())
      << "\n";
  out << "movie_app0_path="
      << (currentMovie_ != nullptr ? currentMovie_->app0Path : std::string())
      << "\n";
  out << "resolved_filesystem_path=" << currentPath_.filesystemPath << "\n";
  out << "resolved_exists=" << (currentPath_.exists ? "true" : "false") << "\n";
  out << "source_uri=" << player_.uri() << "\n";
  out << "backend=" << player_.backendName() << "\n";
  out << "texture_id=" << textureId() << "\n";
  out << "uploader="
      << (ownedUploader_ ? "RendererVideoUploader" : "injected") << "\n";
  if (ownedUploader_) {
    out << "uploader_uploads=" << ownedUploader_->uploads() << "\n";
    out << "uploader_texture_creates=" << ownedUploader_->textureCreates()
        << "\n";
    out << "uploader_texture_updates=" << ownedUploader_->textureUpdates()
        << "\n";
    out << "uploader_texture_releases=" << ownedUploader_->textureReleases()
        << "\n";
  }
  out << "audio_sync=" << audioSyncModeName(config_.audioSync) << "\n";
  out << "audio_track=" << (currentHasAudio_ ? "true" : "false") << "\n";
  out << "audio_available=" << (audioAvailable_ ? "true" : "false") << "\n";
  switch (config_.audioSync) {
    case AudioSyncMode::AudioMaster:
      out << "audio_clock=VideoAudioClockBridge\n";
      break;
    case AudioSyncMode::HostAudioClock:
      out << "audio_clock=HostAudioClock\n";
      break;
    case AudioSyncMode::Ps4AudioOutClock:
      out << "audio_clock=Ps4AudioOutClock\n";
      break;
    case AudioSyncMode::External:
      out << "audio_clock=External\n";
      break;
    case AudioSyncMode::None:
      out << "audio_clock=none\n";
      break;
  }
  if (activeClock_ != nullptr) {
    out << "audio_clock_available="
        << (activeClock_->available() ? "true" : "false") << "\n";
    out << "audio_clock_playing="
        << (activeClock_->isPlaying() ? "true" : "false") << "\n";
    out << "audio_clock_media_time=" << activeClock_->mediaTimeSeconds()
        << "\n";
  } else {
    out << "audio_clock_available=false\n";
    out << "audio_clock_playing=false\n";
    out << "audio_clock_media_time=0.000000\n";
  }
  if (config_.movieAudioEnabled) {
    const dg::video::MovieAudioGrainFeederStats mas = movieAudio_.stats();
    out << "movie_audio.enabled=true\n";
    out << "movie_audio.prepared="
        << (movieAudio_.isPrepared() ? "true" : "false") << "\n";
    out << "movie_audio.path=" << movieAudio_.path() << "\n";
    out << "movie_audio.duration_seconds=" << movieAudio_.durationSeconds()
        << "\n";
    out << "movie_audio.presented_frames=" << movieAudio_.presentedFrames()
        << "\n";
    out << "movie_audio.grains_rendered=" << mas.grainsRendered << "\n";
    out << "movie_audio.full_grains=" << mas.fullGrains << "\n";
    out << "movie_audio.partial_grains=" << mas.partialGrains << "\n";
    out << "movie_audio.starved_grains=" << mas.starvedGrains << "\n";
    out << "movie_audio.paused_grains=" << mas.pausedGrains << "\n";
    out << "movie_audio.frames_rendered=" << mas.framesRendered << "\n";
    out << "movie_audio.content_frames=" << mas.contentFrames << "\n";
    out << "movie_audio.silence_frames=" << mas.silenceFrames << "\n";
    out << "movie_audio.restarts=" << mas.restarts << "\n";
    out << "movie_audio.seeks=" << mas.seeks << "\n";
    out << "movie_audio.eof_grains=" << mas.eofGrains << "\n";
    out << "movie_audio.source_access_units_decoded="
        << movieAudio_.source().accessUnitsDecoded() << "\n";
    out << "movie_audio.source_decode_errors="
        << movieAudio_.source().decodeErrors() << "\n";
    out << "movie_audio.source_seeks=" << movieAudio_.source().seeks()
        << "\n";
    out << "movie_audio.source_tail_zero_frames="
        << movieAudio_.source().tailZeroFrames() << "\n";
    out << "movie_audio.last_error=" << movieAudio_.lastError() << "\n";
  }
  out << "duration_seconds=" << durationSeconds() << "\n";
  out << "position_seconds=" << positionSeconds() << "\n";
  out << "current_frame_index=" << currentFrameIndex() << "\n";
  out << "player_state=" << dg::video::playbackStateName(player_.state())
      << "\n";
  out << "player_info=" << player_.info().width << "x"
      << player_.info().height << "@" << player_.info().fps << " frames="
      << player_.info().frameCount << "\n";
  out << "stats.preloads=" << stats_.preloads << "\n";
  out << "stats.preload_failures=" << stats_.preloadFailures << "\n";
  out << "stats.play_calls=" << stats_.playCalls << "\n";
  out << "stats.pause_calls=" << stats_.pauseCalls << "\n";
  out << "stats.stop_calls=" << stats_.stopCalls << "\n";
  out << "stats.fade_in_starts=" << stats_.fadeInStarts << "\n";
  out << "stats.fade_in_completes=" << stats_.fadeInCompletes << "\n";
  out << "stats.fade_out_starts=" << stats_.fadeOutStarts << "\n";
  out << "stats.fade_out_completes=" << stats_.fadeOutCompletes << "\n";
  out << "stats.stopped_after_fade_outs=" << stats_.stoppedAfterFadeOuts
      << "\n";
  out << "stats.updates=" << stats_.updates << "\n";
  out << "stats.active_updates=" << stats_.activeUpdates << "\n";
  out << "stats.frames_presented=" << stats_.framesPresented << "\n";
  out << "stats.frames_dropped=" << stats_.framesDropped << "\n";
  out << "stats.loops=" << stats_.loops << "\n";
  out << "stats.ends=" << stats_.ends << "\n";
  out << "stats.seeks=" << stats_.seeks << "\n";
  out << "stats.upload_failures=" << stats_.uploadFailures << "\n";
  out << "stats.audio_master_updates=" << stats_.audioMasterUpdates << "\n";
  out << "stats.audio_driven_updates=" << stats_.audioDrivenUpdates << "\n";
  out << "stats.wall_driven_updates=" << stats_.wallDrivenUpdates << "\n";
  out << "stats.audio_fallback_updates=" << stats_.audioFallbackUpdates
      << "\n";
  out << "stats.last_frame_index=" << stats_.lastFrameIndex << "\n";
  out << "player_stats.updates=" << player_.stats().updates << "\n";
  out << "player_stats.frames_presented=" << player_.stats().framesPresented
      << "\n";
  out << "player_stats.frames_dropped=" << player_.stats().framesDropped
      << "\n";
  out << "player_stats.audio_fallback_updates="
      << player_.stats().audioFallbackUpdates << "\n";
  out << "last_error=" << lastError_ << "\n";
  return out.str();
}

}  // namespace dg::runtime
