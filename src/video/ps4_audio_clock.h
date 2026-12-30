// PS4 audio-device master clock for A/V sync (c09 section 5.4).
//
// c09: the sceAudioOut device timeline is the master clock:
//   clock_sec = base + hw_frames / sample_rate
// where hw_frames counts every frame submitted to the device (including
// silence padding on underrun), so the clock keeps advancing in real time even
// when the decoder starves. Underrun padding creates a debt between the audio
// content cursor and the device timeline; the debt is capped at 500 ms
// (24000 frames @ 48 kHz) and repaid gradually at 16 frames/grain (~6.25% of a
// 256-frame grain) so a long starvation cannot drag the clock by seconds.
// Pause freezes the clock (output silence, no advance); seek/flush resets
// hardware count and debt and re-anchors at the requested media time.
//
// This class is dependency-free and host-testable. The s02/sceAudioOut output
// thread feeds it via submitGrain() using sceAudioOutOutput() return status;
// VideoPlayer consumes it through the d11 AudioClock interface.
#pragma once

#include <cstdint>
#include <string>

#include "audio_clock.h"

namespace dg::video {

struct Ps4AudioOutClockConfig {
  uint32_t sampleRate = 48000;
  uint32_t nominalGrainFrames = 256;
  // 500 ms cap at 48 kHz (c09 section 5.4).
  uint32_t maxDebtFrames = 24000;
  // ~6% pull-back: 16 of 256 frames per full-content grain.
  uint32_t repayFramesPerGrain = 16;
  // Small manual A/V trim applied to mediaTimeSeconds (milliseconds).
  double avSyncOffsetMs = 0.0;
};

struct Ps4AudioOutClockStats {
  uint64_t grainsSubmitted = 0;
  uint64_t framesOutput = 0;
  uint64_t contentFrames = 0;
  uint64_t silenceFrames = 0;
  uint64_t underrunGrains = 0;
  uint64_t contentGrains = 0;
  uint64_t repaidFrames = 0;
  uint64_t repaymentGrains = 0;
  uint64_t droppedDebtFrames = 0;  // padding beyond the 500 ms cap
  uint64_t pausedGrains = 0;
  uint64_t seeks = 0;
  uint64_t anchors = 0;
  uint64_t maxDebtFramesObserved = 0;
};

class Ps4AudioOutClock final : public AudioClock {
 public:
  explicit Ps4AudioOutClock(
      const Ps4AudioOutClockConfig& config = Ps4AudioOutClockConfig{});

  // Validates a configuration (sample rate 8000..192000, nonzero nominal
  // grain, non-negative repay/cap, finite trim). On failure keeps the previous
  // configuration and sets *error when non-null.
  bool configure(const Ps4AudioOutClockConfig& config,
                 std::string* error = nullptr);

  const Ps4AudioOutClockConfig& config() const noexcept { return config_; }

  // Anchors the clock at the first decoded audio PTS (or open position).
  // Rejects non-finite values and marks the clock available on success.
  bool anchor(double mediaSeconds);
  // Marks the audio device unavailable/unopened (e.g. movie 51 has no audio
  // track, or sceAudioOutOpen failed). VideoPlayer then falls back to its
  // internal wall clock until a later anchor() succeeds.
  void markUnavailable(const std::string& reason = std::string());
  bool isAnchored() const noexcept { return anchored_; }
  const std::string& unavailableReason() const noexcept {
    return unavailableReason_;
  }

  // Device output callback. `frames` is the device grain size sent to
  // sceAudioOutOutput (e.g. 256); `contentFrames` is how many of those frames
  // contained decoded audio (<= frames). While available && playing the device
  // timeline advances by `frames` regardless of padding. Returns the number of
  // additional decoded content frames the caller should drop/resample-consume
  // on this grain to repay underrun debt (0 unless this was a full-content
  // grain with outstanding debt).
  uint32_t submitGrain(uint32_t frames, uint32_t contentFrames);

  void setPlaying(bool playing) noexcept;
  bool playing() const noexcept { return playing_; }

  void setAvSyncOffsetMs(double offsetMs) noexcept;
  double avSyncOffsetMs() const noexcept { return avSyncOffsetMs_; }

  uint64_t hardwareFrames() const noexcept { return hardwareFrames_; }
  uint32_t debtFrames() const noexcept { return debtFrames_; }
  const Ps4AudioOutClockStats& stats() const noexcept { return stats_; }
  void resetStats() noexcept { stats_ = Ps4AudioOutClockStats{}; }

  // d11 AudioClock interface.
  bool available() const override;
  bool isPlaying() const override;
  double mediaTimeSeconds() const override;
  void onSeek(double mediaSeconds) override;

 private:
  Ps4AudioOutClockConfig config_;
  bool anchored_ = false;
  bool deviceAvailable_ = false;
  bool playing_ = false;
  double baseSeconds_ = 0.0;
  double avSyncOffsetMs_ = 0.0;
  uint64_t hardwareFrames_ = 0;
  uint32_t debtFrames_ = 0;
  std::string unavailableReason_;
  Ps4AudioOutClockStats stats_;
};

}  // namespace dg::video
