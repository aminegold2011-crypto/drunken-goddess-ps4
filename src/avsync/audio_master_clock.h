// Audio-sample master clock with bounded drift correction (task r09).
//
// Responsibilities
//  - Track audio frames rendered by d06 (dg::audio::Mixer / AudioBackend) as the
//    authoritative media timeline: audioSeconds = epochBase + renderedFrames /
//    sampleRate. The counter accumulates across clip loops.
//  - Use the platform monotonic timer to interpolate smoothly between audio
//    callbacks, measure long-term audio-vs-platform drift, and fall back to a
//    platform timeline during stalls/underruns (bounded slew) or when audio is
//    unavailable.
//
// Invariants (documented in docs/architecture/avsync.md)
//  I1  While running in AudioSamples mode with no hard resync, the presentation
//      clock is non-decreasing: |slewRate| <= maxSlewRate <= 0.5, so each update
//      advances by at least (1 - maxSlewRate) * realDt (and by exactly realDt
//      on ticks without new samples).
//  I2  The first observed audio sample of an epoch snaps presentation time to
//      audioSeconds; this is an initial lock, not counted as a hard resync.
//  I3  When new audio samples arrive, residual = audioSeconds - (presentation +
//      realDt). |residual| > hardResyncThresholdSeconds snaps to audioSeconds
//      and increments hardResyncs; otherwise the residual is removed at a rate
//      bounded by maxSlewRate per real second.
//  I4  Audio is master while available and rendering; if no samples advance for
//      stallTimeoutSeconds the clock switches to PlatformTimer (counted once in
//      stallFallbacks) and advances at playbackRate. If samples resume the clock
//      re-locks to audio (slew or hard resync as in I3).
//  I5  notifyUnderrun() counts an underrun immediately; the next update enters
//      PlatformTimer fallback until samples advance again. Audio is counted on
//      notifyUnderrun and the platform timer fills the gap.
//  I6  seek() starts a new epoch at the requested media time, resets the rendered
//      sample counter/drift anchors, preserves running state and cumulative
//      stats. reset() pauses at the requested time and clears all stats.
//  I7  While paused, updates do not advance time and onSamplesRendered() calls
//      are ignored; resuming excludes the paused wall-clock span.
//
// Threading: update()/play()/pause()/seek()/reset() are control-thread calls.
// onSamplesRendered() and notifyUnderrun() may be called from an audio/sink
// thread (atomics only). seek()/reset() reset the sample counter, so a real
// audio thread must be quiesced or commanded to reset via its own queue before
// calling them.
#pragma once

#include <atomic>
#include <cstdint>

#include "avsync/platform_timer.h"

namespace dg::avsync {

constexpr uint32_t kDefaultSampleRate = 48000;  // matches dg::audio::kMixSampleRate

enum class ClockMaster : uint8_t {
  Paused = 0,
  AudioSamples = 1,
  PlatformTimer = 2,
};

const char* clockMasterName(ClockMaster master) noexcept;

struct AudioMasterClockConfig {
  uint32_t sampleRate = kDefaultSampleRate;
  bool audioAvailable = true;
  // Rate applied while the platform timer is master (fallback / silent video).
  // Audio-master content time always advances at 1.0 content second per second.
  double playbackRate = 1.0;
  // No sample progress for this long (playing seconds) switches to the
  // platform timer. <= 0 disables the stall guard (audio master extrapolates).
  double stallTimeoutSeconds = 0.5;
  // Maximum correction rate as a fraction of real time, clamped to [0, 0.5].
  // 0 disables slew (only hard resyncs correct residual).
  double maxSlewRate = 0.05;
  // Residual above this magnitude snaps instead of slewing. <= 0 disables
  // snapping (residual is always slewed).
  double hardResyncThresholdSeconds = 0.25;
};

struct ClockSnapshot {
  ClockMaster master = ClockMaster::Paused;
  bool running = false;
  bool audioAvailable = true;
  // True when audio is available and the clock is currently on the platform
  // fallback timeline (stall timeout or underrun).
  bool audioStalled = false;
  bool underrunActive = false;
  double presentationSeconds = 0.0;      // smoothed drift-corrected clock
  double audioSeconds = 0.0;             // raw sample timeline (epochBase + samples/rate)
  double platformExpectedSeconds = 0.0;  // epochBase + active unpaused platform seconds
  double driftSeconds = 0.0;             // audioSeconds - platformExpectedSeconds
  double driftPpm = 0.0;                 // drift / activePlatformSeconds * 1e6
  double residualSeconds = 0.0;          // last audio-target correction residual
  double slewRate = 0.0;                 // presentation speed correction this update
  double effectiveRate = 0.0;            // (newPresentation - old) / realDt
  double realDeltaSeconds = 0.0;         // platform dt integrated by the last update()
  double presentationDeltaSeconds = 0.0; // presentation change during the last update()
  double stallSeconds = 0.0;             // accumulated no-progress playing time
  double activePlatformSeconds = 0.0;    // unpaused platform seconds since epoch
  uint32_t sampleRate = kDefaultSampleRate;
  uint64_t renderedFrames = 0;           // rendered frames in current epoch
  uint64_t totalRenderedFrames = 0;      // cumulative since construction/reset
  uint64_t underruns = 0;                // cumulative (mirrors stats)
  uint64_t underrunFrames = 0;           // cumulative (mirrors stats)
};

struct ClockStats {
  uint64_t updates = 0;
  uint64_t pausedUpdates = 0;
  uint64_t audioDrivenUpdates = 0;
  uint64_t platformFallbackUpdates = 0;
  uint64_t stallFallbacks = 0;
  uint64_t underruns = 0;
  uint64_t underrunFrames = 0;
  uint64_t hardResyncs = 0;
  uint64_t seeks = 0;
  uint64_t pauses = 0;
  uint64_t resumes = 0;
  double maxAbsDriftSeconds = 0.0;
  double maxAbsResidualSeconds = 0.0;
  double maxAbsSlewRate = 0.0;
};

class AudioMasterClock {
 public:
  AudioMasterClock(const AudioMasterClockConfig& config, PlatformTimer* timer = nullptr);
  ~AudioMasterClock();
  AudioMasterClock(const AudioMasterClock&) = delete;
  AudioMasterClock& operator=(const AudioMasterClock&) = delete;

  // Full reset: pauses at mediaSeconds, starts an empty epoch, clears stats.
  void reset(double mediaSeconds = 0.0);
  // New playback epoch at mediaSeconds: resets rendered samples and drift
  // anchors, preserves running state and cumulative stats.
  void seek(double mediaSeconds);

  void play();
  void pause();
  bool isRunning() const noexcept { return running_.load(std::memory_order_acquire); }

  void setAudioAvailable(bool available);
  bool audioAvailable() const noexcept {
    return audioAvailable_.load(std::memory_order_acquire);
  }
  // Finite > 0 only; invalid values are ignored.
  void setPlaybackRate(double rate) noexcept;

  // Audio thread / pump: call after rendering `frames` stereo frames. Ignored
  // while paused, unavailable, or when frames == 0.
  void onSamplesRendered(uint64_t frames) noexcept;

  // Sink starvation report: counts an underrun and switches the next update to
  // the platform fallback until samples advance again.
  void notifyUnderrun(uint64_t missingFrames = 0) noexcept;

  // Integrates platform elapsed time and rendered samples. Call once per
  // presentation frame on the control thread.
  const ClockSnapshot& update();

  const ClockSnapshot& snapshot() const noexcept { return snapshot_; }
  double presentationTimeSeconds() const noexcept {
    return snapshot_.presentationSeconds;
  }
  double audioTimeSeconds() const noexcept { return snapshot_.audioSeconds; }
  ClockMaster master() const noexcept { return snapshot_.master; }
  bool audioStalled() const noexcept { return snapshot_.audioStalled; }
  bool underrunActive() const noexcept { return snapshot_.underrunActive; }
  // True when audio is available and the last update used/held audio master.
  bool audioLocked() const noexcept {
    return audioAvailable() && snapshot_.running &&
           snapshot_.master == ClockMaster::AudioSamples;
  }

  const AudioMasterClockConfig& config() const noexcept { return config_; }
  const ClockStats& stats() const noexcept { return stats_; }

  // Clamps invalid values to safe defaults (see docs/architecture/avsync.md).
  static AudioMasterClockConfig sanitize(const AudioMasterClockConfig& config) noexcept;

 private:
  void refreshPausedSnapshot() noexcept;
  void syncUnderrunCounters() noexcept;

  AudioMasterClockConfig config_{};
  SystemPlatformTimer ownedTimer_{};
  PlatformTimer* timer_ = nullptr;

  std::atomic<bool> running_{false};
  std::atomic<bool> audioAvailable_{true};
  bool hasFirstSample_ = false;
  bool fallbackActive_ = false;
  bool underrunActive_ = false;

  double epochBaseSeconds_ = 0.0;
  double presentationSeconds_ = 0.0;
  double audioSeconds_ = 0.0;
  double platformExpectedSeconds_ = 0.0;
  double driftSeconds_ = 0.0;
  double driftPpm_ = 0.0;
  double residualSeconds_ = 0.0;
  double slewRate_ = 0.0;
  double effectiveRate_ = 0.0;
  double stallSeconds_ = 0.0;
  double activePlatformSeconds_ = 0.0;
  double lastTimerSeconds_ = 0.0;
  uint64_t samplesObserved_ = 0;
  uint64_t totalSamplesObserved_ = 0;

  std::atomic<uint64_t> renderedFrames_{0};
  std::atomic<uint64_t> underrunCount_{0};
  std::atomic<uint64_t> underrunFrames_{0};
  std::atomic<bool> underrunSignal_{false};

  ClockSnapshot snapshot_{};
  ClockStats stats_{};
};

}  // namespace dg::avsync
