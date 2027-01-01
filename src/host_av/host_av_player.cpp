// Host real audio/video playback path (p74). See host_av_player.h.
#include "host_av/host_av_player.h"

#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <limits>
#include <utility>

#include "host_av/host_movie_audio.h"
#include "video/video_source.h"

#ifndef DG_HOST_AV_REPO_ROOT
#define DG_HOST_AV_REPO_ROOT "."
#endif

namespace dg::host_av {
namespace {

constexpr uint32_t kMovieSampleRate = 48000;

void setError(std::string* error, const std::string& message) {
  if (error != nullptr) *error = message;
}

std::string joinPath(const std::string& a, const std::string& b) {
  return (std::filesystem::path(a) / std::filesystem::path(b))
      .lexically_normal()
      .generic_string();
}

bool isRegularFile(const std::string& path) {
  std::error_code ec;
  return std::filesystem::is_regular_file(std::filesystem::path(path), ec);
}

dg::runtime::AvRuntimeConfig makeAvConfig(
    const HostAvPlayerConfig& config, dg::audio::Mixer* mixer,
    dg::avsync::PlatformTimer* timer,
    dg::video::VideoFrameUploader* uploader) {
  dg::runtime::AvRuntimeConfig av;
  av.video.paths.app0Root = config.app0RootOverride.empty()
                                ? joinPath(config.cacheRoot, "app0")
                                : config.app0RootOverride;
  av.video.backend = dg::runtime::VideoBackendKind::Custom;
  const dg::video::HostMp4Options mp4 = config.mp4;
  av.video.sourceFactory =
      [mp4](const dg::runtime::PreparedMovieInfo& /*movie*/,
            const dg::runtime::ResolvedMoviePath& resolved,
            std::string* error) -> std::unique_ptr<dg::video::VideoSource> {
    if (!resolved.exists) {
      setError(error, "prepared movie file does not exist: " +
                          resolved.filesystemPath);
      return nullptr;
    }
    return dg::video::openHostMp4Source(resolved.filesystemPath, mp4, error);
  };
  av.video.uploader = uploader;
  av.video.audioSync = dg::runtime::AudioSyncMode::External;
  av.video.defaultPlayback = dg::video::PlaybackOptions{};
  av.mixer = mixer;
  av.timer = timer;
  av.audioAvailable = true;
  av.useAudioMaster = true;
  return av;
}

// Incremental FNV-1a 64 over tightly packed rows.
void fnvUpdate(uint64_t& hash, const uint8_t* data, size_t size) noexcept {
  for (size_t i = 0; i < size; ++i) {
    hash ^= static_cast<uint64_t>(data[i]);
    hash *= 1099511628211ull;
  }
}

}  // namespace

std::string defaultHostAvCacheRoot() {
  const char* env = std::getenv("DG_HOST_AV_CACHE");
  if (env != nullptr && env[0] != '\0') return std::string(env);
  return "C:/dgps4-cache/host_av";
}

bool hostAvCacheLooksUsable(const std::string& cacheRoot) {
  if (!isRegularFile(joinPath(cacheRoot, "manifest.json"))) return false;
  if (!isRegularFile(joinPath(cacheRoot, "packs/audio.dgpack"))) return false;
  if (!isRegularFile(joinPath(cacheRoot, "video/movie_00.mp4"))) return false;
  return true;
}

// ===========================================================================
// HostFrameCapture
// ===========================================================================
uint64_t HostFrameCapture::fnv1a64(const uint8_t* data, size_t size) noexcept {
  uint64_t hash = 1469598103934665603ull;
  if (data != nullptr && size > 0) fnvUpdate(hash, data, size);
  return hash;
}

bool HostFrameCapture::upload(const dg::video::VideoFrameView& frame,
                              std::string* error) {
  auto fail = [&](const std::string& message) {
    lastError_ = message;
    ++uploadFailures_;
    setError(error, message);
    return false;
  };
  if (frame.width == 0 || frame.height == 0) {
    return fail("HostFrameCapture: zero frame dimensions");
  }
  if (frame.data == nullptr) {
    return fail("HostFrameCapture: null plane 0");
  }

  uint64_t hash = 1469598103934665603ull;
  double meanLuma = 0.0;
  std::array<uint8_t, 4> rgba0{0, 0, 0, 255};

  switch (frame.format) {
    case dg::video::PixelFormat::Rgba8: {
      const size_t rowBytes = static_cast<size_t>(frame.width) * 4u;
      if (frame.stride < rowBytes ||
          frame.sizeBytes < static_cast<size_t>(frame.stride) * frame.height) {
        return fail("HostFrameCapture: RGBA stride/size too small");
      }
      double sum = 0.0;
      for (uint32_t y = 0; y < frame.height; ++y) {
        const uint8_t* row = frame.data + static_cast<size_t>(y) * frame.stride;
        fnvUpdate(hash, row, rowBytes);
        for (uint32_t x = 0; x < frame.width; ++x) {
          const uint8_t* p = row + static_cast<size_t>(x) * 4u;
          sum += (0.299 * p[0] + 0.587 * p[1] + 0.114 * p[2]) / 255.0;
        }
      }
      meanLuma = sum / (static_cast<double>(frame.width) * frame.height);
      std::memcpy(rgba0.data(), frame.data, 4);
      break;
    }
    case dg::video::PixelFormat::Yuv420p: {
      if (frame.data2 == nullptr || frame.data3 == nullptr) {
        return fail("HostFrameCapture: Yuv420p missing chroma planes");
      }
      if ((frame.width % 2u) != 0 || (frame.height % 2u) != 0) {
        return fail("HostFrameCapture: Yuv420p requires even dimensions");
      }
      const uint32_t cw = frame.width / 2u;
      const uint32_t ch = frame.height / 2u;
      if (frame.stride < frame.width || frame.stride2 < cw ||
          frame.stride3 < cw ||
          frame.sizeBytes < static_cast<size_t>(frame.stride) * frame.height ||
          frame.sizeBytes2 < static_cast<size_t>(frame.stride2) * ch ||
          frame.sizeBytes3 < static_cast<size_t>(frame.stride3) * ch) {
        return fail("HostFrameCapture: Yuv420p stride/size too small");
      }
      double sumY = 0.0;
      for (uint32_t y = 0; y < frame.height; ++y) {
        const uint8_t* row = frame.data + static_cast<size_t>(y) * frame.stride;
        fnvUpdate(hash, row, frame.width);
        for (uint32_t x = 0; x < frame.width; ++x) sumY += row[x];
      }
      for (uint32_t y = 0; y < ch; ++y) {
        fnvUpdate(hash, frame.data2 + static_cast<size_t>(y) * frame.stride2,
                  cw);
      }
      for (uint32_t y = 0; y < ch; ++y) {
        fnvUpdate(hash, frame.data3 + static_cast<size_t>(y) * frame.stride3,
                  cw);
      }
      meanLuma = sumY / (255.0 * static_cast<double>(frame.width) * frame.height);
      const uint8_t y0 = frame.data[0];
      rgba0 = {y0, y0, y0, 255};
      break;
    }
    case dg::video::PixelFormat::Nv12: {
      if (frame.data2 == nullptr) {
        return fail("HostFrameCapture: Nv12 missing UV plane");
      }
      if ((frame.width % 2u) != 0 || (frame.height % 2u) != 0) {
        return fail("HostFrameCapture: Nv12 requires even dimensions");
      }
      const uint32_t ch = frame.height / 2u;
      if (frame.stride < frame.width || frame.stride2 < frame.width ||
          frame.sizeBytes < static_cast<size_t>(frame.stride) * frame.height ||
          frame.sizeBytes2 < static_cast<size_t>(frame.stride2) * ch) {
        return fail("HostFrameCapture: Nv12 stride/size too small");
      }
      double sumY = 0.0;
      for (uint32_t y = 0; y < frame.height; ++y) {
        const uint8_t* row = frame.data + static_cast<size_t>(y) * frame.stride;
        fnvUpdate(hash, row, frame.width);
        for (uint32_t x = 0; x < frame.width; ++x) sumY += row[x];
      }
      for (uint32_t y = 0; y < ch; ++y) {
        fnvUpdate(hash, frame.data2 + static_cast<size_t>(y) * frame.stride2,
                  frame.width);
      }
      meanLuma = sumY / (255.0 * static_cast<double>(frame.width) * frame.height);
      const uint8_t y0 = frame.data[0];
      rgba0 = {y0, y0, y0, 255};
      break;
    }
    default:
      return fail("HostFrameCapture: unsupported pixel format");
  }

  if (uploads_ == 0) firstFrameHash_ = hash;
  lastFrameHash_ = hash;
  if (hashByFrame_.find(frame.frameIndex) != hashByFrame_.end()) {
    ++repeatUploads_;
  }
  hashByFrame_[frame.frameIndex] = hash;
  ++hashCounts_[hash];
  frameIndices_.push_back(frame.frameIndex);
  ++uploads_;
  lastWidth_ = frame.width;
  lastHeight_ = frame.height;
  lastFrameIndex_ = frame.frameIndex;
  lastStride_ = frame.stride;
  lastFormat_ = frame.format;
  lastSizeBytes_ = frame.sizeBytes;
  lastMeanLuma_ = meanLuma;
  lastRgba0_ = rgba0;
  lastError_.clear();
  if (error != nullptr) error->clear();
  return true;
}

void HostFrameCapture::onVideoClosed() { ++closedCalls_; }

void HostFrameCapture::reset() {
  uploads_ = 0;
  uploadFailures_ = 0;
  closedCalls_ = 0;
  repeatUploads_ = 0;
  firstFrameHash_ = 0;
  lastFrameHash_ = 0;
  lastWidth_ = 0;
  lastHeight_ = 0;
  lastFrameIndex_ = 0;
  lastStride_ = 0;
  lastFormat_ = dg::video::PixelFormat::Rgba8;
  lastSizeBytes_ = 0;
  lastMeanLuma_ = 0.0;
  lastRgba0_ = {0, 0, 0, 0};
  hashCounts_.clear();
  hashByFrame_.clear();
  frameIndices_.clear();
  lastError_.clear();
}

bool HostFrameCapture::hasFrameHash(uint32_t frameIndex,
                                    uint64_t* hash) const noexcept {
  const auto it = hashByFrame_.find(frameIndex);
  if (it == hashByFrame_.end()) return false;
  if (hash != nullptr) *hash = it->second;
  return true;
}

// ===========================================================================
// HostAvPlayer
// ===========================================================================
HostAvPlayer::HostAvPlayer(HostAvPlayerConfig config)
    : config_(std::move(config)),
      av_(makeAvConfig(config_, &movieMixer_, &timer_, &capture_)) {}

HostAvPlayer::~HostAvPlayer() {
  stopMovieAudioVoice();
  if (cueAudioEnabled_) {
    audioService_.shutdown();
  }
}

bool HostAvPlayer::init(std::string* error) {
  if (initialized_) return true;
  auto fail = [&](const std::string& message) {
    setError(error, message);
    return false;
  };
  if (!hostAvCacheLooksUsable(config_.cacheRoot)) {
    return fail("host A/V cache not staged at '" + config_.cacheRoot +
                "' (need manifest.json, packs/audio.dgpack, "
                "video/movie_00.mp4); run: python "
                "tools/host_av/prepare_host_av_cache.py --cache-dir " +
                config_.cacheRoot);
  }
  repoRoot_ =
      config_.repoRoot.empty() ? std::string(DG_HOST_AV_REPO_ROOT)
                               : config_.repoRoot;
  const std::string manifestPath =
      joinPath(repoRoot_, "data/audio/audio_cue_manifest.json");
  const std::string catalogPath =
      joinPath(repoRoot_, "data/audio/audio_catalog.json");
  const std::string moviesManifestPath =
      joinPath(repoRoot_, "analysis/video/prepared_movies_manifest.json");
  for (const std::string& path :
       {manifestPath, catalogPath, moviesManifestPath}) {
    if (!isRegularFile(path)) {
      return fail("host A/V player: required repository file missing: " +
                  path);
    }
  }

  dg::assets::AssetRegistry::MountOptions mountOptions;
  mountOptions.asset_root = config_.cacheRoot;
  mountOptions.verify_pack_sha256 = config_.verifyPackSha256;
  mountOptions.verify_loose_sha256 = false;
  mountOptions.verify_entry_sha256 = false;
  mountOptions.validate_loose_on_mount = false;
  mountOptions.degrade_on_pack_failure = true;
  mountOptions.load_resident = false;
  mountOptions.preload_on_mount = false;
  mountOptions.cache_budget_bytes = 96ull * 1024ull * 1024ull;
  const dg::assets::Status mountStatus =
      dg::assets::AssetRegistry::mount(mountOptions, registry_);
  if (!mountStatus.ok()) {
    return fail("host A/V player: asset mount failed: " +
                mountStatus.message);
  }
  if (!registry_.mounted()) {
    return fail("host A/V player: asset registry not mounted after mount()");
  }

  cueAudioEnabled_ = false;
  if (config_.enableCueAudio) {
    if (!initCueAudio(error)) return false;
  }

  dg::runtime::ManifestValidationReport report;
  std::string manifestError;
  if (!av_.loadManifest(moviesManifestPath, &report, &manifestError)) {
    return fail("host A/V player: prepared movie manifest: " +
                manifestError);
  }

  timer_.reset(0.0);
  const size_t samples = static_cast<size_t>(config_.blockFrames) * 2u;
  movieBuffer_.assign(samples, 0.0f);
  cueBuffer_.assign(samples, 0.0f);
  mixedBuffer_.assign(samples, 0.0f);
  cueEvents_.clear();
  cueResults_.clear();
  stats_ = HostAvStats{};
  lastFrame_ = HostAvFrame{};
  lastVideoLoops_ = 0;
  initialized_ = true;
  if (error != nullptr) error->clear();
  return true;
}

bool HostAvPlayer::initCueAudio(std::string* error) {
  if (config_.blockFrames == 0) {
    setError(error, "host A/V player: blockFrames must be > 0");
    return false;
  }
  dg::audio::AudioServiceConfig config;
  config.manifestPath = joinPath(repoRoot_, "data/audio/audio_cue_manifest.json");
  config.catalogPath = joinPath(repoRoot_, "data/audio/audio_catalog.json");
  config.registry = &registry_;
  config.masterVolume = 1.0f;
  std::string serviceError;
  if (!audioService_.init(config, &serviceError)) {
    setError(error, "host A/V player: audio service init failed: " +
                        serviceError);
    return false;
  }
  cueAudioEnabled_ = true;
  stats_.cueAudioInitialized = true;
  return true;
}

void HostAvPlayer::stopMovieAudioVoice() {
  if (movieAudioVoice_ != dg::audio::kInvalidVoiceHandle) {
    movieMixer_.stopVoice(movieAudioVoice_);
    movieAudioVoice_ = dg::audio::kInvalidVoiceHandle;
  }
}

void HostAvPlayer::startMovieAudioVoice(size_t startFrame, bool loop) {
  stopMovieAudioVoice();
  if (!movieAudioClip_ || movieAudioClip_->frameCount() == 0) return;
  auto stream =
      std::make_shared<MovieAudioStream>(movieAudioClip_, startFrame);
  dg::audio::VoiceParams params;
  params.bus = dg::audio::BusId::Master;
  params.volume = 1.0f;
  params.pan = 0.0f;
  params.loop = loop;
  movieAudioVoice_ = movieMixer_.addStreaming(std::move(stream), params);
  movieAudioStartFrame_ = startFrame;
}

bool HostAvPlayer::ensureMovieAudioForCurrentMovie(std::string* error) {
  movieAudioClip_.reset();
  if (!av_.video().hasAudioTrack()) {
    stats_.movieAudioDecodeFrames = 0;
    stats_.movieAudioTrimFrames = 0;
    return true;
  }
  const std::string mp4Path = av_.video().currentPath().filesystemPath;
  HostMovieAudioDecodeOptions decodeOptions;
  decodeOptions.ffmpegPath = config_.mp4.ffmpegPath;
  std::shared_ptr<const dg::audio::AudioClip> clip;
  std::string decodeError;
  if (!decodeHostMovieAudioToClip(mp4Path, decodeOptions, &clip,
                                  &decodeError)) {
    setError(error, "host A/V player: " + decodeError);
    return false;
  }
  if (clip->sampleRate() != kMovieSampleRate || clip->channels() != 2) {
    setError(error, "host A/V player: decoded movie audio spec mismatch");
    return false;
  }
  movieAudioClip_ = clip;
  stats_.movieAudioDecodeFrames = clip->frameCount();
  const double expectedFrames =
      av_.video().durationSeconds() * static_cast<double>(kMovieSampleRate);
  stats_.movieAudioTrimFrames =
      static_cast<int64_t>(clip->frameCount()) -
      static_cast<int64_t>(std::llround(expectedFrames));
  return true;
}

void HostAvPlayer::syncMovieAudioAfterPlay() {
  if (!movieAudioClip_) return;
  if (movieAudioVoice_ != dg::audio::kInvalidVoiceHandle &&
      movieMixer_.isVoiceActive(movieAudioVoice_)) {
    return;
  }
  const int loopCount = av_.video().playbackOptions().loopCount;
  startMovieAudioVoice(0, loopCount < 0);
}

void HostAvPlayer::refreshStatsFromAv() {
  const dg::runtime::AvRuntimeStats& avStats = av_.stats();
  stats_.frames = avStats.frames;
  stats_.plays = avStats.plays;
  stats_.pauses = avStats.pauses;
  stats_.stops = avStats.stops;
  stats_.seeks = avStats.seeks;
  stats_.preloads = avStats.preloads;
  stats_.preloadFailures = avStats.preloadFailures;
  stats_.videoFramesPresented = avStats.videoFramesPresented;
  stats_.videoLoops = avStats.videoLoops;
  stats_.videoEnds = avStats.videoEnds;
  const dg::avsync::ClockStats clockStats = av_.masterClock().stats();
  stats_.maxAbsDriftSeconds = clockStats.maxAbsDriftSeconds;
  stats_.maxAbsResidualSeconds = clockStats.maxAbsResidualSeconds;
  stats_.audioDrivenClockUpdates = clockStats.audioDrivenUpdates;
  stats_.platformFallbackUpdates = clockStats.platformFallbackUpdates;
  stats_.stallFallbacks = clockStats.stallFallbacks;
  stats_.hardResyncs = clockStats.hardResyncs;
  const dg::runtime::VideoServiceStats& videoStats = av_.video().stats();
  stats_.videoAudioDrivenUpdates = videoStats.audioDrivenUpdates;
  stats_.videoWallDrivenUpdates = videoStats.wallDrivenUpdates;
  stats_.videoAudioFallbackUpdates = videoStats.audioFallbackUpdates;
  stats_.cueAudio =
      cueAudioEnabled_ ? audioService_.stats() : dg::audio::AudioServiceStats{};
}

bool HostAvPlayer::preloadMovie(std::string_view key,
                                const dg::video::PlaybackOptions& options,
                                std::string* error) {
  if (!initialized_) {
    setError(error, "host A/V player: not initialized");
    return false;
  }
  stopMovieAudioVoice();
  movieAudioClip_.reset();
  stats_.movieAudioDecodeFrames = 0;
  stats_.movieAudioTrimFrames = 0;
  lastVideoLoops_ = 0;
  std::string preloadError;
  if (!av_.preloadMovie(key, options, &preloadError)) {
    refreshStatsFromAv();
    setError(error, preloadError);
    return false;
  }
  std::string audioError;
  if (!ensureMovieAudioForCurrentMovie(&audioError)) {
    // A movie that declares an audio track must have its real audio decoded;
    // do not silently fall back to a silent video with an audio timeline.
    (void)av_.stop();
    refreshStatsFromAv();
    setError(error, audioError);
    return false;
  }
  lastVideoLoops_ = av_.video().playbackStats().loops;
  refreshStatsFromAv();
  if (error != nullptr) error->clear();
  return true;
}

bool HostAvPlayer::preloadMovie(std::string_view key, std::string* error) {
  return preloadMovie(key, dg::video::PlaybackOptions{}, error);
}

bool HostAvPlayer::play(double fadeInSeconds) {
  if (!initialized_) return false;
  if (!av_.play(fadeInSeconds)) {
    refreshStatsFromAv();
    return false;
  }
  syncMovieAudioAfterPlay();
  refreshStatsFromAv();
  return true;
}

bool HostAvPlayer::pause() {
  if (!initialized_) return false;
  const bool ok = av_.pause();
  refreshStatsFromAv();
  return ok;
}

bool HostAvPlayer::stop() {
  if (!initialized_) return false;
  const bool ok = av_.stop();
  stopMovieAudioVoice();
  movieAudioClip_.reset();
  stats_.movieAudioDecodeFrames = 0;
  stats_.movieAudioTrimFrames = 0;
  lastVideoLoops_ = 0;
  refreshStatsFromAv();
  return ok;
}

bool HostAvPlayer::seek(double seconds) {
  if (!initialized_) return false;
  if (!std::isfinite(seconds)) return false;
  const bool hadMovie = av_.video().player().isOpen();
  if (!av_.seek(seconds)) return false;
  if (movieAudioClip_) {
    if (hadMovie) {
      const double pos = std::max(0.0, av_.video().positionSeconds());
      size_t startFrame = static_cast<size_t>(
          std::llround(pos * static_cast<double>(kMovieSampleRate)));
      if (startFrame > movieAudioClip_->frameCount()) {
        startFrame = movieAudioClip_->frameCount();
      }
      const int loopCount = av_.video().playbackOptions().loopCount;
      startMovieAudioVoice(startFrame, loopCount < 0);
    } else {
      stopMovieAudioVoice();
    }
  }
  refreshStatsFromAv();
  return true;
}

bool HostAvPlayer::setLooping(bool enabled) {
  if (!initialized_) return false;
  const bool ok = av_.setLooping(enabled);
  if (ok && movieAudioVoice_ != dg::audio::kInvalidVoiceHandle) {
    (void)movieMixer_.setVoiceLoop(movieAudioVoice_, enabled);
  }
  refreshStatsFromAv();
  return ok;
}

bool HostAvPlayer::setLoopCount(int loopCount) {
  if (!initialized_) return false;
  const bool ok = av_.setLoopCount(loopCount);
  if (ok && movieAudioVoice_ != dg::audio::kInvalidVoiceHandle) {
    (void)movieMixer_.setVoiceLoop(movieAudioVoice_, loopCount < 0);
  }
  refreshStatsFromAv();
  return ok;
}

bool HostAvPlayer::setPlaybackRate(double rate) {
  if (!initialized_) return false;
  const bool ok = av_.setPlaybackRate(rate);
  refreshStatsFromAv();
  return ok;
}

// --- Cue audio forwarding ---------------------------------------------------
dg::audio::AudioRequestId HostAvPlayer::playAsset(
    std::string_view cueOrAsset, const dg::audio::PlayOptions& options) {
  if (!cueAudioEnabled_) return dg::audio::kInvalidAudioRequestId;
  return audioService_.playAsset(cueOrAsset, options);
}

dg::audio::AudioRequestId HostAvPlayer::playBgm(
    std::string_view cueOrAsset, const dg::audio::PlayOptions& options) {
  if (!cueAudioEnabled_) return dg::audio::kInvalidAudioRequestId;
  return audioService_.playBgm(cueOrAsset, options);
}

dg::audio::AudioRequestId HostAvPlayer::playSe(
    std::string_view cueOrAsset, const dg::audio::PlayOptions& options) {
  if (!cueAudioEnabled_) return dg::audio::kInvalidAudioRequestId;
  return audioService_.playSe(cueOrAsset, options);
}

dg::audio::AudioRequestId HostAvPlayer::playVoice(
    std::string_view cueOrAsset, const dg::audio::PlayOptions& options) {
  if (!cueAudioEnabled_) return dg::audio::kInvalidAudioRequestId;
  return audioService_.playVoice(cueOrAsset, options);
}

dg::audio::AudioRequestId HostAvPlayer::stopBgm(dg::audio::BgmSlot slot,
                                                float fadeOutMs) {
  if (!cueAudioEnabled_) return dg::audio::kInvalidAudioRequestId;
  return audioService_.stopBgm(slot, fadeOutMs);
}

dg::audio::AudioRequestId HostAvPlayer::stopAllBgm(float fadeOutMs) {
  if (!cueAudioEnabled_) return dg::audio::kInvalidAudioRequestId;
  return audioService_.stopAllBgm(fadeOutMs);
}

dg::audio::AudioRequestId HostAvPlayer::setBgmPaused(dg::audio::BgmSlot slot,
                                                     bool paused) {
  if (!cueAudioEnabled_) return dg::audio::kInvalidAudioRequestId;
  return audioService_.setBgmPaused(slot, paused);
}

dg::audio::AudioRequestId HostAvPlayer::stopSe(uint64_t playbackId,
                                               float fadeOutMs) {
  if (!cueAudioEnabled_) return dg::audio::kInvalidAudioRequestId;
  return audioService_.stopSe(playbackId, fadeOutMs);
}

dg::audio::AudioRequestId HostAvPlayer::stopAllSe() {
  if (!cueAudioEnabled_) return dg::audio::kInvalidAudioRequestId;
  return audioService_.stopAllSe();
}

dg::audio::AudioRequestId HostAvPlayer::stopVoice(uint64_t playbackId,
                                                  float fadeOutMs) {
  if (!cueAudioEnabled_) return dg::audio::kInvalidAudioRequestId;
  return audioService_.stopVoice(playbackId, fadeOutMs);
}

dg::audio::AudioRequestId HostAvPlayer::stopAllVoices() {
  if (!cueAudioEnabled_) return dg::audio::kInvalidAudioRequestId;
  return audioService_.stopAllVoices();
}

dg::audio::AudioRequestId HostAvPlayer::setBusGain(dg::audio::BusId bus,
                                                   float gain) {
  if (!cueAudioEnabled_) return dg::audio::kInvalidAudioRequestId;
  return audioService_.setBusGain(bus, gain);
}

dg::audio::AudioRequestId HostAvPlayer::setMasterVolume(float gain) {
  if (!cueAudioEnabled_) return dg::audio::kInvalidAudioRequestId;
  return audioService_.setMasterVolume(gain);
}

// --- Deterministic pump -----------------------------------------------------
HostAvFrame HostAvPlayer::stepFrame() {
  HostAvFrame frame;
  if (!initialized_ || config_.blockFrames == 0) return frame;
  const size_t frames = config_.blockFrames;
  const size_t samples = frames * 2u;

  // Deterministic platform time integration (see docs/architecture/avsync.md).
  timer_.advance(config_.frameSeconds);

  // 1. Movie audio + master clock sample pump. While the presentation clock is
  //    paused the mixer is not pulled so the movie audio stream stays frozen at
  //    the exact sample position where playback paused.
  std::fill(movieBuffer_.begin(), movieBuffer_.end(), 0.0f);
  if (av_.isRunning()) {
    av_.renderAudio(movieBuffer_.data(), frames);
    ++stats_.audioBlocks;
    stats_.audioFramesRendered += frames;
  }

  // 2. Cue audio (BGM/SE/Voice) renders every step, independent of movie state.
  std::fill(cueBuffer_.begin(), cueBuffer_.end(), 0.0f);
  if (cueAudioEnabled_) {
    audioService_.render(cueBuffer_.data(), frames);
    cueResults_.clear();
    dg::audio::AudioCommandResult result;
    while (audioService_.pollResult(result)) {
      cueResults_.push_back(result);
    }
    dg::audio::AudioServiceEvent event;
    while (cueEvents_.size() < 65536u && audioService_.pollEvent(event)) {
      cueEvents_.push_back(event);
    }
  }

  // 3. Sum the two stereo mixes, clamp and track peaks.
  float moviePeak = 0.0f;
  float cuePeak = 0.0f;
  float mixedPeak = 0.0f;
  uint64_t clipped = 0;
  for (size_t i = 0; i < samples; ++i) {
    const float m = movieBuffer_[i];
    const float c = cueBuffer_[i];
    const float am = std::fabs(m);
    const float ac = std::fabs(c);
    if (am > moviePeak) moviePeak = am;
    if (ac > cuePeak) cuePeak = ac;
    float s = m + c;
    if (s > 1.0f) {
      s = 1.0f;
      ++clipped;
    } else if (s < -1.0f) {
      s = -1.0f;
      ++clipped;
    }
    if (std::fabs(s) > mixedPeak) mixedPeak = std::fabs(s);
    mixedBuffer_[i] = s;
  }
  stats_.peakMovieAudio = std::max(stats_.peakMovieAudio, moviePeak);
  stats_.peakCueAudio = std::max(stats_.peakCueAudio, cuePeak);
  stats_.peakMixed = std::max(stats_.peakMixed, mixedPeak);
  stats_.clippedOutputSamples += clipped;

  // 4. Single presentation tick: master clock update -> video update/upload.
  const dg::runtime::AvFrameReport report = av_.tickFrame();

  const uint64_t loopsNow = av_.video().playbackStats().loops;
  if (movieAudioClip_ && movieAudioVoice_ != dg::audio::kInvalidVoiceHandle) {
    const bool ended = report.videoEnded ||
                       report.videoState == dg::runtime::VideoServiceState::Ended ||
                       report.videoState == dg::runtime::VideoServiceState::Idle ||
                       report.videoState == dg::runtime::VideoServiceState::Error;
    if (ended) {
      stopMovieAudioVoice();
    } else if (loopsNow > lastVideoLoops_) {
      // Finite loop: restart the movie audio at the wrapped media position.
      const bool infinite = av_.video().playbackOptions().loopCount < 0;
      if (!infinite &&
          movieAudioVoice_ != dg::audio::kInvalidVoiceHandle) {
        const double pos = std::max(0.0, report.videoPositionSeconds);
        size_t startFrame = static_cast<size_t>(
            std::llround(pos * static_cast<double>(kMovieSampleRate)));
        if (startFrame > movieAudioClip_->frameCount()) {
          startFrame = movieAudioClip_->frameCount();
        }
        startMovieAudioVoice(startFrame, false);
      }
    }
  }
  if (loopsNow > lastVideoLoops_) lastVideoLoops_ = loopsNow;

  frame.frame = report.frame;
  frame.videoActive = report.videoActive;
  frame.videoState = report.videoState;
  frame.videoFramePresented = report.videoFramePresented;
  frame.videoEnded = report.videoEnded;
  frame.videoLoops = static_cast<uint32_t>(std::min<uint64_t>(
      av_.stats().videoLoops, std::numeric_limits<uint32_t>::max()));
  frame.videoFrameIndex = report.frameIndex;
  frame.videoPositionSeconds = report.videoPositionSeconds;
  frame.videoDurationSeconds = report.videoDurationSeconds;
  frame.presentationSeconds = report.presentationSeconds;
  frame.audioSeconds = report.audioSeconds;
  frame.clockMaster = report.master;
  frame.movieAudioPeak = moviePeak;
  frame.cueAudioPeak = cuePeak;
  frame.mixedPeak = mixedPeak;
  frame.mixedClippedSamples = clipped;

  lastFrame_ = frame;
  refreshStatsFromAv();
  return frame;
}

HostAvFrame HostAvPlayer::stepFrames(size_t count) {
  HostAvFrame frame = lastFrame_;
  for (size_t i = 0; i < count; ++i) {
    frame = stepFrame();
  }
  return frame;
}

}  // namespace dg::host_av
