#include "runtime/app_audio.h"

#include <algorithm>
#include <cmath>
#include <stdexcept>

namespace dg::app {
namespace {
constexpr double kTwoPi = 6.283185307179586476925286766559;
}

AppAudio::AppAudio(std::uint32_t sample_rate, double beep_seconds, double beep_hz)
    : sample_rate_(sample_rate > 0 ? sample_rate : 48000u),
      mixer_(sample_rate_, 64) {
  confirm_clip_ = makeToneClip(sample_rate_, beep_seconds, beep_hz, 0.5f);
  cancel_clip_ = makeToneClip(sample_rate_, beep_seconds * 0.8, beep_hz * 0.5, 0.35f);
}

std::shared_ptr<const dg::audio::AudioClip> AppAudio::makeToneClip(
    std::uint32_t sample_rate, double seconds, double hz, float amplitude) {
  if (sample_rate == 0) {
    sample_rate = 48000u;
  }
  if (!(seconds > 0.0)) {
    seconds = 0.05;
  }
  if (!(hz > 0.0)) {
    hz = 440.0;
  }
  const std::size_t frames = static_cast<std::size_t>(
      std::max<std::uint32_t>(1u, static_cast<std::uint32_t>(seconds * sample_rate)));
  std::vector<float> samples(frames, 0.0f);
  const double inv_rate = 1.0 / static_cast<double>(sample_rate);
  const double attack = 0.004;  // 4 ms linear attack
  for (std::size_t i = 0; i < frames; ++i) {
    const double t = static_cast<double>(i) * inv_rate;
    const double progress = static_cast<double>(i) / static_cast<double>(frames);
    const double envelope_attack =
        attack > 0.0 ? std::min(1.0, t / attack) : 1.0;
    const double envelope_decay = 1.0 - progress;
    const double value =
        static_cast<double>(amplitude) * envelope_attack * envelope_decay *
        std::sin(kTwoPi * hz * t);
    samples[i] = static_cast<float>(value);
  }
  return std::make_shared<const dg::audio::AudioClip>(
      std::move(samples), sample_rate, 1);
}

void AppAudio::playUiConfirm() {
  if (confirm_clip_ == nullptr) {
    return;
  }
  dg::audio::VoiceParams params;
  params.bus = dg::audio::BusId::UI;
  params.volume = 0.5f;
  params.pan = 0.0f;
  params.loop = false;
  if (mixer_.addOneShot(confirm_clip_, params) != dg::audio::kInvalidVoiceHandle) {
    ++one_shots_;
  }
}

void AppAudio::playUiCancel() {
  if (cancel_clip_ == nullptr) {
    return;
  }
  dg::audio::VoiceParams params;
  params.bus = dg::audio::BusId::UI;
  params.volume = 0.4f;
  params.pan = 0.0f;
  params.loop = false;
  if (mixer_.addOneShot(cancel_clip_, params) != dg::audio::kInvalidVoiceHandle) {
    ++one_shots_;
  }
}

AudioTickResult AppAudio::renderTick(double dt) {
  AudioTickResult result;
  if (!(dt > 0.0) || !std::isfinite(dt)) {
    return result;
  }
  elapsed_seconds_ += dt;
  const double target_exact =
      elapsed_seconds_ * static_cast<double>(sample_rate_) + 1e-9;
  const std::uint64_t target_frames =
      target_exact <= 0.0 ? 0u : static_cast<std::uint64_t>(std::floor(target_exact));
  if (target_frames <= total_frames_) {
    return result;
  }
  std::uint64_t frames = target_frames - total_frames_;
  // Keep a single tick bounded (10 simulated seconds) so absurd dt values
  // cannot request unbounded scratch memory.
  const std::uint64_t max_frames = static_cast<std::uint64_t>(sample_rate_) * 10ull;
  if (frames > max_frames) {
    frames = max_frames;
  }

  scratch_.assign(static_cast<std::size_t>(frames) * 2u, 0.0f);
  mixer_.renderFloat(scratch_.data(), static_cast<std::size_t>(frames));

  float peak = 0.0f;
  bool nonzero = false;
  for (float sample : scratch_) {
    const float magnitude = std::fabs(sample);
    if (magnitude > 0.0f) {
      nonzero = true;
      if (magnitude > peak) {
        peak = magnitude;
      }
    }
  }

  total_frames_ += frames;
  ++blocks_rendered_;
  if (nonzero) {
    ++nonzero_blocks_;
  }
  if (peak > peak_abs_) {
    peak_abs_ = peak;
  }

  result.frames = frames;
  result.nonzero = nonzero;
  result.peak = peak;
  return result;
}

void AppAudio::shutdown() { mixer_.stopAllVoices(); }

}  // namespace dg::app
