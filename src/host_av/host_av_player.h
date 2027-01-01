// Host real audio/video playback path (p74).
//
// HostAvPlayer wires the real converted assets into the existing runtime
// contracts:
//
//   prepared_movies_manifest.json + movies/movie_XX.mp4 (app0Root)
//     -> VideoService (VideoBackendKind::Custom)
//          -> dg::video::HostMp4VideoSource  (real H.264 decode via FFmpeg CLI)
//          -> HostFrameCapture               (VideoFrameUploader; hashes/pixels)
//     -> AvRuntime (r09 PresentationScheduler + AudioMasterClock + r25
//                   VideoService tick)
//          -> dg::audio::Mixer movieMixer_   (movie AAC track -> float clip ->
//                                             looping/seeking MovieAudioStream)
//     renderAudio() feeds the master clock every block; tickFrame() advances
//     the VideoPlayer against that audio clock (ClockSource::Audio).
//
//   AssetRegistry (host_av cache: manifest.json + real packs/audio*.dgpack)
//     -> AudioService (cue manifest + catalog -> AssetRegistryCueAssetProvider
//        -> CueController -> Mixer): real SE/ME/Voice PCM clips and streaming
//        BGM from the original converted packs with recovered cue semantics
//        (2 BGM slots + crossfade, loop/once, pause/resume, SE pool, voice
//        queue + BGM ducking).
//
// Per stepFrame(): 1/60 s of ManualPlatformTimer time is integrated, 800
// stereo frames (48000/60) are rendered from both mixes (movieMixer via
// AvRuntime::renderAudio -> AudioMasterClock samples, AudioService -> cue
// buffer) and summed/clamped to the caller-visible mixed buffer, then
// AvRuntime::tickFrame() advances the clock and uploads the selected video
// frame. The host path is deterministic/offline (WAV capture / test harness);
// the same interfaces are reused unchanged by PS4 backends (p25/p26/p63/p64).
#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <map>
#include <memory>
#include <set>
#include <string>
#include <string_view>
#include <vector>

#include "assets/asset_registry.h"
#include "avsync/audio_master_clock.h"
#include "avsync/platform_timer.h"
#include "dg/audio/audio_service.hpp"
#include "dg/audio/mixer.hpp"
#include "runtime/av_runtime.h"
#include "video/host_mp4_source.h"
#include "video/video_uploader.h"

namespace dg::host_av {

// VideoFrameUploader used by HostAvPlayer (and reusable by host tests). It
// validates every uploaded frame, hashes the full frame bytes (FNV-1a 64),
// records per-frame indices/hashes and computes the mean luma of the last
// frame; it does not retain whole frames.
class HostFrameCapture final : public dg::video::VideoFrameUploader {
 public:
  bool upload(const dg::video::VideoFrameView& frame,
              std::string* error) override;
  void onVideoClosed() override;

  void reset();

  uint64_t uploads() const noexcept { return uploads_; }
  uint64_t uploadFailures() const noexcept { return uploadFailures_; }
  uint64_t closedCalls() const noexcept { return closedCalls_; }
  uint64_t uniqueFrameHashes() const noexcept { return hashCounts_.size(); }
  uint64_t firstFrameHash() const noexcept { return firstFrameHash_; }
  uint64_t lastFrameHash() const noexcept { return lastFrameHash_; }
  bool hasFrameHash(uint32_t frameIndex, uint64_t* hash) const noexcept;
  uint64_t repeatedFrameUploads() const noexcept { return repeatUploads_; }
  const std::vector<uint32_t>& frameIndices() const noexcept {
    return frameIndices_;
  }
  uint32_t lastWidth() const noexcept { return lastWidth_; }
  uint32_t lastHeight() const noexcept { return lastHeight_; }
  uint32_t lastFrameIndex() const noexcept { return lastFrameIndex_; }
  uint32_t lastStride() const noexcept { return lastStride_; }
  dg::video::PixelFormat lastFormat() const noexcept { return lastFormat_; }
  uint64_t lastSizeBytes() const noexcept { return lastSizeBytes_; }
  double lastMeanLuma() const noexcept { return lastMeanLuma_; }
  std::array<uint8_t, 4> lastRgba0() const noexcept { return lastRgba0_; }
  const std::string& lastError() const noexcept { return lastError_; }

  static uint64_t fnv1a64(const uint8_t* data, size_t size) noexcept;

 private:
  uint64_t uploads_ = 0;
  uint64_t uploadFailures_ = 0;
  uint64_t closedCalls_ = 0;
  uint64_t repeatUploads_ = 0;
  uint64_t firstFrameHash_ = 0;
  uint64_t lastFrameHash_ = 0;
  uint32_t lastWidth_ = 0;
  uint32_t lastHeight_ = 0;
  uint32_t lastFrameIndex_ = 0;
  uint32_t lastStride_ = 0;
  dg::video::PixelFormat lastFormat_ = dg::video::PixelFormat::Rgba8;
  uint64_t lastSizeBytes_ = 0;
  double lastMeanLuma_ = 0.0;
  std::array<uint8_t, 4> lastRgba0_{};
  std::map<uint64_t, uint32_t> hashCounts_;
  std::map<uint32_t, uint64_t> hashByFrame_;
  std::vector<uint32_t> frameIndices_;
  std::string lastError_;
};

struct HostAvPlayerConfig {
  // Host A/V cache staged by tools/host_av/prepare_host_av_cache.py:
  // <cache>/manifest.json, packs/audio*.dgpack, video/movie_XX.mp4,
  // app0/movies/movie_XX.mp4.
  std::string cacheRoot = "C:/dgps4-cache/host_av";
  // Repository root used for data/audio/audio_*.json and
  // analysis/video/prepared_movies_manifest.json (defaults to the repo root
  // baked in at build time when empty).
  std::string repoRoot;
  // Optional override for the prepared-movie app0 root that contains
  // movies/movie_XX.mp4 (defaults to <cacheRoot>/app0). Used by tests that
  // substitute a synthetic movie while keeping the staged real cache.
  std::string app0RootOverride;
  dg::video::HostMp4Options mp4{};
  // Deterministic A/V pump: blockFrames stereo frames per step at 48 kHz and
  // frameSeconds of platform time per step (defaults are exactly 1/60 s).
  uint32_t blockFrames = 800;
  double frameSeconds = 1.0 / 60.0;
  bool enableCueAudio = true;
  bool verifyPackSha256 = true;
};

struct HostAvFrame {
  uint64_t frame = 0;
  bool videoActive = false;
  dg::runtime::VideoServiceState videoState =
      dg::runtime::VideoServiceState::Idle;
  bool videoFramePresented = false;
  bool videoEnded = false;
  uint32_t videoLoops = 0;
  uint32_t videoFrameIndex = 0xFFFFFFFFu;
  double videoPositionSeconds = 0.0;
  double videoDurationSeconds = 0.0;
  double presentationSeconds = 0.0;
  double audioSeconds = 0.0;
  dg::avsync::ClockMaster clockMaster = dg::avsync::ClockMaster::Paused;
  float movieAudioPeak = 0.0f;
  float cueAudioPeak = 0.0f;
  float mixedPeak = 0.0f;
  uint64_t mixedClippedSamples = 0;
};

struct HostAvStats {
  uint64_t frames = 0;
  uint64_t audioBlocks = 0;
  uint64_t audioFramesRendered = 0;
  uint64_t clippedOutputSamples = 0;
  float peakMovieAudio = 0.0f;
  float peakCueAudio = 0.0f;
  float peakMixed = 0.0f;
  uint64_t videoFramesPresented = 0;
  uint64_t videoLoops = 0;
  uint64_t videoEnds = 0;
  uint64_t plays = 0;
  uint64_t pauses = 0;
  uint64_t stops = 0;
  uint64_t seeks = 0;
  uint64_t preloads = 0;
  uint64_t preloadFailures = 0;
  double maxAbsDriftSeconds = 0.0;
  double maxAbsResidualSeconds = 0.0;
  uint64_t audioDrivenClockUpdates = 0;
  uint64_t platformFallbackUpdates = 0;
  uint64_t stallFallbacks = 0;
  uint64_t hardResyncs = 0;
  uint64_t videoAudioDrivenUpdates = 0;
  uint64_t videoWallDrivenUpdates = 0;
  uint64_t videoAudioFallbackUpdates = 0;
  uint64_t movieAudioDecodeFrames = 0;
  int64_t movieAudioTrimFrames = 0;
  bool cueAudioInitialized = false;
  uint64_t cueVideoFramesWithAudio = 0;
  dg::audio::AudioServiceStats cueAudio{};
};

class HostAvPlayer {
 public:
  explicit HostAvPlayer(HostAvPlayerConfig config = {});
  ~HostAvPlayer();

  HostAvPlayer(const HostAvPlayer&) = delete;
  HostAvPlayer& operator=(const HostAvPlayer&) = delete;

  // Mounts the asset registry, loads the audio cue manifest/catalog into the
  // AudioService, validates the prepared movie manifest and configures the
  // VideoService custom FFmpeg MP4 source factory.
  bool init(std::string* error = nullptr);
  bool initialized() const noexcept { return initialized_; }

  const HostAvPlayerConfig& config() const noexcept { return config_; }
  const HostFrameCapture& capture() const noexcept { return capture_; }
  dg::runtime::AvRuntime& av() noexcept { return av_; }
  const dg::runtime::AvRuntime& av() const noexcept { return av_; }
  dg::assets::AssetRegistry& registry() noexcept { return registry_; }
  dg::audio::AudioService* audioService() noexcept {
    return cueAudioEnabled_ ? &audioService_ : nullptr;
  }

  // --- Movie transport ------------------------------------------------------
  bool preloadMovie(std::string_view key,
                    const dg::video::PlaybackOptions& options,
                    std::string* error = nullptr);
  bool preloadMovie(std::string_view key, std::string* error = nullptr);
  bool play(double fadeInSeconds = -1.0);
  bool pause();
  bool stop();
  bool seek(double seconds);
  bool setLooping(bool enabled);
  bool setLoopCount(int loopCount);
  bool setPlaybackRate(double rate);
  // Skip = stop the current movie immediately (equivalent to video stop; any
  // active movie audio voice is stopped as well).
  bool skip() { return stop(); }

  // --- Cue audio requests (forwarded to AudioService; lock-free ring) -------
  dg::audio::AudioRequestId playAsset(
      std::string_view cueOrAsset, const dg::audio::PlayOptions& options = {});
  dg::audio::AudioRequestId playBgm(
      std::string_view cueOrAsset, const dg::audio::PlayOptions& options = {});
  dg::audio::AudioRequestId playSe(
      std::string_view cueOrAsset, const dg::audio::PlayOptions& options = {});
  dg::audio::AudioRequestId playVoice(
      std::string_view cueOrAsset, const dg::audio::PlayOptions& options = {});
  dg::audio::AudioRequestId stopBgm(
      dg::audio::BgmSlot slot = dg::audio::BgmSlot::Auto,
      float fadeOutMs = -1.0f);
  dg::audio::AudioRequestId stopAllBgm(float fadeOutMs = -1.0f);
  dg::audio::AudioRequestId setBgmPaused(dg::audio::BgmSlot slot,
                                         bool paused);
  dg::audio::AudioRequestId stopSe(uint64_t playbackId,
                                   float fadeOutMs = 0.0f);
  dg::audio::AudioRequestId stopAllSe();
  dg::audio::AudioRequestId stopVoice(uint64_t playbackId,
                                      float fadeOutMs = 0.0f);
  dg::audio::AudioRequestId stopAllVoices();
  dg::audio::AudioRequestId setBusGain(dg::audio::BusId bus, float gain);
  dg::audio::AudioRequestId setMasterVolume(float gain);

  // --- Deterministic pump ---------------------------------------------------
  // Advances one 1/60 s step: render both mixes, report movie frames to the
  // master clock, tick the AvRuntime, collect AudioService results/events.
  HostAvFrame stepFrame();
  HostAvFrame stepFrames(size_t count);

  const HostAvStats& stats() const noexcept { return stats_; }
  const HostAvFrame& lastFrame() const noexcept { return lastFrame_; }
  // Last mixed interleaved stereo buffer (2 * blockFrames floats, clamped).
  const std::vector<float>& lastMixedAudio() const noexcept {
    return mixedBuffer_;
  }
  const std::vector<dg::audio::AudioServiceEvent>& cueEvents() const noexcept {
    return cueEvents_;
  }
  const std::vector<dg::audio::AudioCommandResult>& cueResults() const noexcept {
    return cueResults_;
  }
  void clearCueEvents() noexcept { cueEvents_.clear(); }
  // Decoded movie audio clip/voice diagnostics (empty when silent/unloaded).
  bool hasMovieAudio() const noexcept { return movieAudioClip_ != nullptr; }
  size_t movieAudioFrames() const noexcept {
    return movieAudioClip_ ? movieAudioClip_->frameCount() : 0;
  }
  bool movieAudioVoiceActive() const noexcept {
    return movieAudioVoice_ != dg::audio::kInvalidVoiceHandle;
  }
  const dg::audio::Mixer& movieMixer() const noexcept { return movieMixer_; }

 private:
  bool initCueAudio(std::string* error);
  void stopMovieAudioVoice();
  void startMovieAudioVoice(size_t startFrame, bool loop);
  bool ensureMovieAudioForCurrentMovie(std::string* error);
  void syncMovieAudioAfterPlay();
  void refreshStatsFromAv();

  HostAvPlayerConfig config_;
  std::string repoRoot_;
  bool initialized_ = false;
  bool cueAudioEnabled_ = false;

  dg::assets::AssetRegistry registry_;
  dg::audio::AudioService audioService_;
  dg::audio::Mixer movieMixer_{48000, 8};
  dg::avsync::ManualPlatformTimer timer_;
  HostFrameCapture capture_;
  dg::runtime::AvRuntime av_;

  std::shared_ptr<const dg::audio::AudioClip> movieAudioClip_;
  dg::audio::VoiceHandle movieAudioVoice_ = dg::audio::kInvalidVoiceHandle;
  size_t movieAudioStartFrame_ = 0;
  uint64_t lastVideoLoops_ = 0;

  std::vector<float> movieBuffer_;
  std::vector<float> cueBuffer_;
  std::vector<float> mixedBuffer_;
  std::vector<dg::audio::AudioServiceEvent> cueEvents_;
  std::vector<dg::audio::AudioCommandResult> cueResults_;
  HostAvStats stats_{};
  HostAvFrame lastFrame_{};
};

// Returns the default host_av cache root (DG_HOST_AV_CACHE env var when set,
// else C:/dgps4-cache/host_av).
std::string defaultHostAvCacheRoot();

// True when `cacheRoot` has manifest.json and at least one real audio pack +
// one loose movie video/movie_00.mp4 (used by tests for graceful skip).
bool hostAvCacheLooksUsable(const std::string& cacheRoot);

}  // namespace dg::host_av
