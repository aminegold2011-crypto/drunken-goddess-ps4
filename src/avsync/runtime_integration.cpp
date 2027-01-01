#include "avsync/runtime_integration.h"

#include <algorithm>
#include <utility>

#include "dg/audio/mixer.hpp"
#include "host_sources.h"

namespace dg::avsync {

MixerClockPump::MixerClockPump(dg::audio::Mixer* mixer,
                               AudioMasterClock* clock) noexcept
    : mixer_(mixer), clock_(clock) {}

MixerClockPump::MixerClockPump(dg::audio::Mixer* mixer,
                               PresentationScheduler* scheduler) noexcept
    : mixer_(mixer), clock_(scheduler != nullptr ? &scheduler->clock() : nullptr) {}

void MixerClockPump::renderCallback(void* user, float* interleavedStereo,
                                    size_t frames) noexcept {
  if (user == nullptr) {
    return;
  }
  static_cast<MixerClockPump*>(user)->render(interleavedStereo, frames);
}

void MixerClockPump::render(float* interleavedStereo, size_t frames) noexcept {
  if (frames == 0) {
    return;
  }
  if (interleavedStereo != nullptr) {
    if (mixer_ != nullptr) {
      mixer_->renderFloat(interleavedStereo, frames);
    } else {
      std::fill(interleavedStereo,
                interleavedStereo + frames * static_cast<size_t>(2), 0.0f);
    }
  }
  callbacks_.fetch_add(1, std::memory_order_relaxed);
  framesRendered_.fetch_add(frames, std::memory_order_relaxed);
  if (clock_ != nullptr) {
    clock_->onSamplesRendered(frames);
  }
}

void MixerClockPump::reportUnderrun(uint64_t missingFrames) noexcept {
  underrunReports_.fetch_add(1, std::memory_order_relaxed);
  if (clock_ != nullptr) {
    clock_->notifyUnderrun(missingFrames);
  }
}

bool openHostVideoOnScheduler(PresentationScheduler& scheduler,
                              const std::string& path,
                              const dg::video::DirectoryFrameHints& hints,
                              const dg::video::PlaybackOptions& options,
                              dg::video::VideoFrameUploader* uploader,
                              std::string* error) {
  std::string sourceError;
  std::unique_ptr<dg::video::VideoSource> source =
      dg::video::openHostSource(path, hints, &sourceError);
  if (!source) {
    if (error != nullptr) {
      *error = sourceError.empty() ? std::string("openHostSource failed")
                                   : sourceError;
    }
    return false;
  }
  return scheduler.openVideo(std::move(source), path, options, uploader, error);
}

}  // namespace dg::avsync
