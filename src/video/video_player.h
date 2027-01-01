// Deterministic host video player / frame sequencer.
//
// Responsibilities:
//  - own a VideoSource (host directory, DGFV container, or PS4 decode hook)
//  - drive frame selection from either an AudioClock (audio master when
//    available+playing+advancing) or an internal wall timeline advanced by
//    update(deltaSeconds)
//  - handle pause/resume, seek, finite/infinite looping, playback rate and
//    catch-up frame-drop accounting
//  - upload the current RGBA8 frame to a VideoFrameUploader
//
// No threads or platform APIs are used here; the host frame loop calls
// update(dt) once per tick. That keeps timing deterministic and directly
// unit-testable.
#pragma once

#include <cstdint>
#include <memory>
#include <string>
#include <vector>

#include "audio_clock.h"
#include "video_source.h"
#include "video_types.h"
#include "video_uploader.h"

namespace dg::video {

class VideoPlayer {
 public:
  VideoPlayer();
  ~VideoPlayer();

  VideoPlayer(const VideoPlayer&) = delete;
  VideoPlayer& operator=(const VideoPlayer&) = delete;

  // Takes ownership of `source`. `uploader` must be non-null. `audioClock` is
  // optional. Opens `source` at `uri`, resets playback to t=0 and leaves the
  // player Paused (unless options.autoplay is true).
  bool open(std::unique_ptr<VideoSource> source, const std::string& uri,
            const PlaybackOptions& options, VideoFrameUploader* uploader,
            AudioClock* audioClock = nullptr, std::string* error = nullptr);

  // Closes the source, notifies the uploader (onVideoClosed) and resets
  // playback geometry/state. Playback stats remain readable until next open().
  void close();

  void play();
  void pause();

  // Seeks to `seconds`, clamped to [0, duration]. The new frame is uploaded on
  // the next update() (even while paused). Seeking out of Ended returns to
  // Paused. Returns false if closed or seconds is not finite. When
  // `notifyAudio` is false the caller has already re-anchored the shared
  // audio clock atomically with its PCM reposition (VideoService::seek with
  // movie audio); otherwise the audio clock gets onSeek(clamped).
  bool seek(double seconds, bool notifyAudio = true);

  // Convenience wrappers around options().loopCount.
  void setLooping(bool enabled) noexcept;
  void setLoopCount(int loopCount) noexcept;
  bool setPlaybackRate(double rate) noexcept;

  // Advances playback by `deltaSeconds` and uploads a frame if the selected
  // frame changed (or was invalidated by seek/open/loop/retry).
  UpdateResult update(double deltaSeconds);

  PlaybackState state() const noexcept;
  bool isOpen() const noexcept;
  bool isPlaying() const noexcept;
  const VideoInfo& info() const noexcept;
  const PlaybackOptions& options() const noexcept;
  const PlaybackStats& stats() const noexcept;
  double positionSeconds() const noexcept;
  double durationSeconds() const noexcept;
  uint32_t currentFrameIndex() const noexcept;
  const std::string& lastError() const noexcept;
  const std::string& uri() const noexcept;
  const char* backendName() const noexcept;
  bool isHardwareAccelerated() const noexcept;

  // Human-readable deterministic timing/statistics report (also used by the
  // test executable's --timing-report output).
  std::string makeTimingReport() const;

  static constexpr uint32_t kInvalidFrame = 0xFFFFFFFFu;

 private:
  bool presentFrame(uint32_t frameIndex, double mediaTime,
                    ClockSource clockSource, int64_t unwrappedFrame,
                    UpdateResult& result);
  bool resetEpoch(double seconds, bool notifyAudio);
  uint32_t frameIndexForTime(double localTimeSeconds) const noexcept;

  std::unique_ptr<VideoSource> source_;
  VideoFrameUploader* uploader_ = nullptr;
  AudioClock* audioClock_ = nullptr;
  std::string uri_;
  VideoInfo info_;
  PlaybackOptions options_;
  PlaybackState state_ = PlaybackState::Closed;

  // Runtime timeline state.
  double wallTime_ = 0.0;        // absolute epoch timeline, advanced by dt*rate
  double currentMediaTime_ = 0.0;  // clip-local position [0, duration]
  int64_t currentLap_ = 0;       // lap index relative to current epoch
  uint64_t loopsCompleted_ = 0;  // cumulative loop crossings (session)
  bool hasPresentedFrame_ = false;
  bool frameNeedsUpload_ = true;
  uint32_t displayedFrameIndex_ = kInvalidFrame;
  double displayedMediaTime_ = 0.0;
  int64_t lastUnwrappedFrame_ = -1;
  int64_t endedUnwrappedFrame_ = -1;

  // Audio clock health tracking.
  bool hasAudioTimelineSample_ = false;
  double lastAudioSampleTime_ = 0.0;
  double audioStallSeconds_ = 0.0;
  bool audioFallbackActive_ = false;

  std::vector<uint8_t> frameBuffer_;
  std::string lastError_;
  PlaybackStats stats_;
};

}  // namespace dg::video
