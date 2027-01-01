// r11 runtime shell - deterministic offline audio seam.
//
// Wraps the d06 dg::audio::Mixer (no device thread) and renders exactly the
// number of stereo frames implied by each fixed timestep. Confirm/cancel input
// edges trigger deterministic synthetic UI one-shots so the trace reports
// non-silent audio blocks without any game audio files.
#pragma once

#include <cstdint>
#include <memory>
#include <vector>

#include "dg/audio/audio_clip.hpp"
#include "dg/audio/mixer.hpp"

namespace dg::app {

struct AudioTickResult {
  std::uint64_t frames = 0;
  bool nonzero = false;
  float peak = 0.0f;
};

class AppAudio {
 public:
  explicit AppAudio(std::uint32_t sample_rate = 48000, double beep_seconds = 0.05,
                    double beep_hz = 880.0);

  // Adds a deterministic UI one-shot (master bus is left at unity).
  void playUiConfirm();
  void playUiCancel();

  // Renders exactly the frames needed to reach elapsed*rate after adding `dt`.
  AudioTickResult renderTick(double dt);

  // Stops all voices (called before teardown).
  void shutdown();

  std::uint32_t sampleRate() const { return sample_rate_; }
  std::uint64_t totalFrames() const { return total_frames_; }
  std::uint64_t blocksRendered() const { return blocks_rendered_; }
  std::uint64_t nonzeroBlocks() const { return nonzero_blocks_; }
  std::uint64_t oneShotsTriggered() const { return one_shots_; }
  std::uint64_t voicesFinished() const { return mixer_.stats().voicesFinished; }
  std::uint64_t voicesStarted() const { return mixer_.stats().voicesStarted; }
  float peakAmplitude() const { return peak_abs_; }
  bool sawNonSilence() const { return peak_abs_ > 0.0f; }
  const dg::audio::Mixer& mixer() const { return mixer_; }

 private:
  static std::shared_ptr<const dg::audio::AudioClip> makeToneClip(
      std::uint32_t sample_rate, double seconds, double hz, float amplitude);

  std::uint32_t sample_rate_ = 48000;
  dg::audio::Mixer mixer_;
  std::shared_ptr<const dg::audio::AudioClip> confirm_clip_;
  std::shared_ptr<const dg::audio::AudioClip> cancel_clip_;
  std::vector<float> scratch_;
  double elapsed_seconds_ = 0.0;
  std::uint64_t total_frames_ = 0;
  std::uint64_t blocks_rendered_ = 0;
  std::uint64_t nonzero_blocks_ = 0;
  std::uint64_t one_shots_ = 0;
  float peak_abs_ = 0.0f;
};

}  // namespace dg::app
