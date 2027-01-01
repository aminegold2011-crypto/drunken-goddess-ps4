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
// Threading (fix05, agent-10): the production audio thread calls submitGrain()
// from the sceAudioOut output callback while the game/render thread calls
// mediaTimeSeconds(), isPlaying(), stats(), hardwareFrames(), debtFrames(),
// setPlaying(), onSeek(), anchor() and markUnavailable(). All shared state is
// therefore protected: writers serialize through a tiny spin lock and publish
// through an odd/even sequence counter; readers (mediaTimeSeconds(), stats())
// take a wait-free consistent snapshot and never block the audio thread, and
// config()/unavailableReason() briefly spin on their small guards. configure()
// is a setup-time operation (must not race with rendering);
// setAvSyncOffsetMs() is safe at any time.
//
// This class is dependency-free and host-testable. The s02/sceAudioOut output
// thread feeds it via submitGrain() using sceAudioOutOutput() return status;
// MovieAudioGrainFeeder (movie_audio_output.h) fills each grain from decoded
// PCM and applies the returned repayment drop; VideoPlayer consumes the clock
// through the d11 AudioClock interface.
#pragma once

#include <atomic>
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
  ~Ps4AudioOutClock() override = default;

  Ps4AudioOutClock(const Ps4AudioOutClock&) = delete;
  Ps4AudioOutClock& operator=(const Ps4AudioOutClock&) = delete;

  // Validates a configuration (sample rate 8000..192000, nonzero nominal
  // grain, non-negative repay/cap, finite trim). On failure keeps the previous
  // configuration and sets *error when non-null. Setup-time only: must not be
  // called concurrently with submitGrain()/mediaTimeSeconds().
  bool configure(const Ps4AudioOutClockConfig& config,
                 std::string* error = nullptr);

  // Returns a snapshot of the active configuration (includes the current
  // avSyncOffsetMs set through setAvSyncOffsetMs()).
  Ps4AudioOutClockConfig config() const noexcept;

  // Anchors the clock at the first decoded audio PTS (or open position).
  // Rejects non-finite values and marks the clock available on success.
  // Safe from the game thread while the audio thread submits grains.
  bool anchor(double mediaSeconds);
  // Marks the audio device unavailable/unopened (e.g. movie 51 has no audio
  // track, or sceAudioOutOpen failed). VideoPlayer then falls back to its
  // internal wall clock until a later anchor() succeeds.
  void markUnavailable(const std::string& reason = std::string());
  bool isAnchored() const noexcept {
    return (flags_.load(std::memory_order_acquire) & kFlagAnchored) != 0;
  }
  std::string unavailableReason() const;

  // Device output callback. `frames` is the device grain size sent to
  // sceAudioOutOutput (e.g. 256); `contentFrames` is how many of those frames
  // contained decoded audio (<= frames). While available && playing the device
  // timeline advances by `frames` regardless of padding. Returns the number of
  // additional decoded content frames the caller should drop/resample-consume
  // on this grain to repay underrun debt (0 unless this was a full-content
  // grain with outstanding debt). Safe to call from the audio thread.
  //
  // submitGrain() evaluates available/playing at submission time. Callers
  // that already decided per grain whether they rendered playing PCM or
  // paused silence (MovieAudioGrainFeeder) should instead use the two
  // state-explicit calls below so a concurrent pause()/resume() cannot
  // reclassify an in-flight grain (silence counted as device frames, or
  // decoded PCM consumed while the timeline stays frozen).
  uint32_t submitGrain(uint32_t frames, uint32_t contentFrames);

  // Counts a grain that was rendered as paused silence (device timeline and
  // hardwareFrames stay frozen even if setPlaying(true) races in).
  void notePausedGrain(uint32_t frames);

  // Counts a grain that was rendered as playing PCM. Advances the device
  // timeline whenever the clock is available, even if setPlaying(false) races
  // in after the PCM was consumed; if unavailable, counts as paused.
  uint32_t submitPlayingGrain(uint32_t frames, uint32_t contentFrames);

  void setPlaying(bool playing) noexcept;
  bool playing() const noexcept {
    return (flags_.load(std::memory_order_acquire) & kFlagPlaying) != 0;
  }

  void setAvSyncOffsetMs(double offsetMs) noexcept;
  double avSyncOffsetMs() const noexcept {
    return bitsToDouble(avOffsetBits_.load(std::memory_order_relaxed));
  }

  uint64_t hardwareFrames() const noexcept {
    return hardwareFrames_.load(std::memory_order_relaxed);
  }
  uint32_t debtFrames() const noexcept {
    return debtFrames_.load(std::memory_order_relaxed);
  }
  // Consistent snapshot of all counters (safe while grains are submitted).
  Ps4AudioOutClockStats stats() const noexcept;
  void resetStats() noexcept;

  // d11 AudioClock interface.
  bool available() const override;
  bool isPlaying() const override;
  double mediaTimeSeconds() const override;
  void onSeek(double mediaSeconds) override;

 private:
  static constexpr uint8_t kFlagAnchored = 1u << 0;
  static constexpr uint8_t kFlagDeviceAvailable = 1u << 1;
  static constexpr uint8_t kFlagPlaying = 1u << 2;

  struct Snapshot {
    bool anchored = false;
    bool deviceAvailable = false;
    bool playing = false;
    double baseSeconds = 0.0;
    uint64_t hardwareFrames = 0;
    uint32_t debtFrames = 0;
    double avSyncOffsetMs = 0.0;
  };

  static double bitsToDouble(uint64_t bits) noexcept;
  static uint64_t doubleToBits(double value) noexcept;

  void lockWriter() const noexcept;
  void unlockWriter() const noexcept;
  void beginWrite() noexcept;
  void endWrite() noexcept;
  bool readSnapshot(Snapshot* out) const noexcept;
  void setReason(std::string* reason, const std::string& value) const noexcept;
  // Timeline bookkeeping for an accepted playing grain; caller holds the
  // writer lock and has already verified the clock is available.
  uint32_t submitPlayingGrainLocked(uint32_t frames, uint32_t contentFrames);

  // Setup-time configuration (written only by configure()).
  Ps4AudioOutClockConfig config_;

  // Sequence lock: even = stable, odd = writer active.
  mutable std::atomic<uint32_t> seq_{0};
  mutable std::atomic<bool> writeLock_{false};
  mutable std::atomic<bool> reasonLock_{false};

  // Shared timeline state (atomic so the seqlock reader is race-free).
  std::atomic<uint8_t> flags_{0};
  std::atomic<uint64_t> baseBits_{0};
  std::atomic<uint64_t> avOffsetBits_{0};
  std::atomic<uint64_t> hardwareFrames_{0};
  std::atomic<uint32_t> debtFrames_{0};

  // Shared statistics.
  std::atomic<uint64_t> grainsSubmitted_{0};
  std::atomic<uint64_t> framesOutput_{0};
  std::atomic<uint64_t> contentFrames_{0};
  std::atomic<uint64_t> silenceFrames_{0};
  std::atomic<uint64_t> underrunGrains_{0};
  std::atomic<uint64_t> contentGrains_{0};
  std::atomic<uint64_t> repaidFrames_{0};
  std::atomic<uint64_t> repaymentGrains_{0};
  std::atomic<uint64_t> droppedDebtFrames_{0};
  std::atomic<uint64_t> pausedGrains_{0};
  std::atomic<uint64_t> seeks_{0};
  std::atomic<uint64_t> anchors_{0};
  std::atomic<uint64_t> maxDebtFramesObserved_{0};

  mutable std::string unavailableReason_;
};

}  // namespace dg::video
