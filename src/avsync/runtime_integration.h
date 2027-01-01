// r01 vertical-slice integration helpers for the A/V sync module (task r09).
//
// MixerClockPump bridges the d06 audio backend render callback to the master
// clock:
//
//   dg::audio::AudioBackend -> renderCallback(user, interleaved, frames)
//     -> MixerClockPump::render()
//          -> dg::audio::Mixer::renderFloat(interleaved, frames)
//          -> AudioMasterClock::onSamplesRendered(frames)
//
// The render callback is real-time safe with respect to the pump itself
// (no allocation, atomics only; Mixer thread-safety rules still apply, see
// src/audio/include/dg/audio/mixer.hpp). Calling render() while the clock is
// paused is harmless: the clock ignores rendered frames while paused.
//
// Typical r01 host wiring:
//
//   dg::render::Renderer renderer;
//   renderer.initialize({dg::render::BackendKind::Software, 640, 360});
//   dg::audio::Mixer mixer;                       // 48 kHz stereo
//   // ... add BGM voices to mixer ...
//   dg::avsync::PresentationScheduler scheduler(schedulerConfig, &timer);
//   scheduler.attachGameLoop(&gameLoop);          // optional d08 coupling
//   dg::avsync::MixerClockPump pump(&mixer, &scheduler);
//   dg::audio::WavFileBackend backend(wavConfig);
//   backend.open({48000, 2}, &dg::avsync::MixerClockPump::renderCallback,
//                &pump);
//   backend.start();
//   dg::avsync::RendererVideoUploader uploader(&renderer);
//   dg::avsync::openHostVideoOnScheduler(scheduler, videoPath, hints,
//                                        options, &uploader, &error);
//   scheduler.play();
//   for (;;) {
//     timer.advance(1.0 / 60.0);                 // or real platform timer
//     backend.renderOffline(800);                // pulls 800 frames -> pump
//     const auto report = scheduler.tick();      // clock + video + game loop
//   }
//
// With a realtime backend, the backend calls renderCallback from its audio
// thread and the host loop calls scheduler.tick() once per presented frame;
// no other synchronization is needed because the clock's sample/underrun
// inputs are atomics.
#pragma once

#include <atomic>
#include <cstddef>
#include <cstdint>
#include <memory>
#include <string>

#include "avsync/audio_master_clock.h"
#include "avsync/presentation_scheduler.h"
#include "host_sources.h"
#include "video_types.h"

namespace dg::audio {
class Mixer;
}

namespace dg::avsync {

class MixerClockPump {
 public:
  MixerClockPump(dg::audio::Mixer* mixer, AudioMasterClock* clock) noexcept;
  MixerClockPump(dg::audio::Mixer* mixer, PresentationScheduler* scheduler) noexcept;

  // AudioRenderCallback trampoline; pass `this` as the callback user pointer.
  static void renderCallback(void* user, float* interleavedStereo,
                             size_t frames) noexcept;

  // Renders `frames` interleaved stereo frames through the d06 mixer (writes
  // silence if mixer() is null) and reports them to the master clock.
  void render(float* interleavedStereo, size_t frames) noexcept;

  // Sink starvation report (e.g. PS4 AudioOut underrun): forwards to
  // AudioMasterClock::notifyUnderrun without rendering frames.
  void reportUnderrun(uint64_t missingFrames = 0) noexcept;

  dg::audio::Mixer* mixer() const noexcept { return mixer_; }
  AudioMasterClock* clock() const noexcept { return clock_; }
  uint64_t callbacks() const noexcept {
    return callbacks_.load(std::memory_order_relaxed);
  }
  uint64_t framesRendered() const noexcept {
    return framesRendered_.load(std::memory_order_relaxed);
  }
  uint64_t underrunReports() const noexcept {
    return underrunReports_.load(std::memory_order_relaxed);
  }

 private:
  dg::audio::Mixer* mixer_ = nullptr;
  AudioMasterClock* clock_ = nullptr;
  std::atomic<uint64_t> callbacks_{0};
  std::atomic<uint64_t> framesRendered_{0};
  std::atomic<uint64_t> underrunReports_{0};
};

// Host convenience for r01: opens a directory sequence or DGFV file at `path`
// (see src/video/host_sources.h) and hands it to scheduler.openVideo() with
// `uploader`, which may be a RendererVideoUploader, a MemoryFrameUploader or
// null for callback-only use. Caller keeps ownership of `uploader`.
bool openHostVideoOnScheduler(PresentationScheduler& scheduler,
                              const std::string& path,
                              const dg::video::DirectoryFrameHints& hints,
                              const dg::video::PlaybackOptions& options,
                              dg::video::VideoFrameUploader* uploader,
                              std::string* error = nullptr);

}  // namespace dg::avsync
