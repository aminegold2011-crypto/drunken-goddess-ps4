// fix05 agent-14: loop-wrap debt-clear atomicity probe.
//
// Compares the pre-fix three-step loop-wrap sequence used by a12
// (feeder.restart -> clock.clearDebt -> feeder.clearRepayment) against the
// atomic feeder.restartAndClearClockDebt(pos, false, &clock) on production
// Ps4AudioOutClock + MovieAudioGrainFeeder with a two-thread hammer.
//
// The callback thread is gated inside the source seek (which runs holding the
// feeder lock), so every hammer grain it renders happens AFTER the source
// reposition. Old sequence: a grain that wins the lock before clock.clearDebt()
// submits NEW-lap PCM while old-lap debt is still live -> submitGrain returns
// repay=16 (clock.repaidFrames increments), and a following grain may drop 16
// frames of new-lap PCM. Atomic sequence: debt is cleared under the same
// feeder lock, so repaidFrames / repayFramesDropped must stay 0.
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <string>
#include <thread>
#include <vector>

#include "video/movie_audio_output.h"
#include "video/ps4_audio_clock.h"

using dg::video::MovieAudioGrainFeeder;
using dg::video::MovieAudioPcmSource;
using dg::video::Ps4AudioOutClock;

namespace {

constexpr uint32_t kGrain = 256;
constexpr uint32_t kChannels = 2;

class GatedRampSource final : public MovieAudioPcmSource {
 public:
  explicit GatedRampSource(uint64_t frames) : frames_(frames) {}

  bool seekTo(double mediaSeconds, std::string* error) override {
    if (!std::isfinite(mediaSeconds) || mediaSeconds < 0.0) {
      if (error != nullptr) *error = "bad seek time";
      return false;
    }
    const uint64_t target =
        static_cast<uint64_t>(std::llround(mediaSeconds * 48000.0));
    pos_ = target < frames_ ? target : frames_;
    ++seeks;
    if (gate_ != nullptr) {
      gate_->store(true, std::memory_order_release);
      while (!entered_->load(std::memory_order_acquire)) {
        std::this_thread::yield();
      }
      std::this_thread::sleep_for(std::chrono::milliseconds(1));
    }
    return true;
  }

  size_t readPcm(int16_t* dst, size_t maxFrames) override {
    size_t n = 0;
    while (n < maxFrames && pos_ < frames_) {
      dst[n * 2] = static_cast<int16_t>((pos_ * 7u) & 0x7fffu);
      dst[n * 2 + 1] = static_cast<int16_t>((pos_ * 13u) & 0x7fffu);
      ++pos_;
      ++n;
    }
    return n;
  }

  bool atEnd() const override { return pos_ >= frames_; }

  std::atomic<bool>* gate_ = nullptr;
  std::atomic<bool>* entered_ = nullptr;
  uint64_t seeks = 0;

 private:
  uint64_t frames_;
  uint64_t pos_ = 0;
};

struct TrialResult {
  uint64_t repaidFrames = 0;
  uint64_t repayGrains = 0;
  uint64_t droppedFrames = 0;
  uint64_t contentFrames = 0;
  uint64_t grains = 0;
  bool pcmContiguous = true;
  bool called = false;
};

TrialResult runTrial(bool atomic, uint64_t loopStartFrame) {
  TrialResult out;
  Ps4AudioOutClock clock;
  (void)clock.anchor(0.0);
  clock.setPlaying(true);
  GatedRampSource source(48000 * 8);
  MovieAudioGrainFeeder feeder;
  (void)feeder.setSource(&source);

  // Seed old-lap tail underrun debt (256 frames), no pending repayment yet.
  (void)clock.submitGrain(kGrain, 0);

  std::atomic<bool> gate{false};
  std::atomic<bool> entered{false};
  source.gate_ = &gate;
  source.entered_ = &entered;
  constexpr uint32_t kHammerGrains = 16;
  std::vector<int16_t> hammer(kHammerGrains * kGrain * kChannels, 0);
  std::thread audio([&]() {
    while (!gate.load(std::memory_order_acquire)) std::this_thread::yield();
    entered.store(true, std::memory_order_release);
    for (uint32_t g = 0; g < kHammerGrains; ++g) {
      const uint32_t content = feeder.renderGrain(
          hammer.data() + static_cast<size_t>(g) * kGrain * kChannels, kGrain,
          &clock);
      if (content == kGrain) {
        out.contentFrames += content;
        out.grains += 1;
      }
    }
  });

  const double pos = static_cast<double>(loopStartFrame) / 48000.0;
  std::string err;
  if (atomic) {
    out.called =
        feeder.restartAndClearClockDebt(pos, /*applyPrimingTrim=*/false, &clock,
                                        &err);
  } else {
    // Pre-fix a12 loop-wrap sequence in VideoService.
    out.called = feeder.restart(pos, /*applyPrimingTrim=*/false, &err);
    if (out.called) {
      clock.clearDebt();
      feeder.clearRepayment();
    }
  }
  audio.join();

  const auto cs = clock.stats();
  const auto fs = feeder.stats();
  out.repaidFrames = cs.repaidFrames;
  out.repayGrains = cs.repaymentGrains;
  out.droppedFrames = fs.repayFramesDropped;
  out.pcmContiguous = (out.grains == kHammerGrains);
  for (uint64_t g = 0; g < kHammerGrains && out.pcmContiguous; ++g) {
    for (uint64_t f = 0; f < kGrain; ++f) {
      const uint64_t srcFrame = loopStartFrame + g * kGrain + f;
      const int16_t l = static_cast<int16_t>((srcFrame * 7u) & 0x7fffu);
      const int16_t r = static_cast<int16_t>((srcFrame * 13u) & 0x7fffu);
      if (hammer[(g * kGrain + f) * 2] != l ||
          hammer[(g * kGrain + f) * 2 + 1] != r) {
        out.pcmContiguous = false;
        break;
      }
    }
  }
  return out;
}

}  // namespace

int main(int argc, char** argv) {
  int trials = argc > 1 ? std::atoi(argv[1]) : 200;
  if (trials <= 0) trials = 200;
  constexpr uint64_t kLoopStart = 512;

  uint64_t oldBugTrials = 0, oldRepaidTrials = 0, oldDropTrials = 0;
  uint64_t oldMaxDropped = 0, oldCallFailures = 0;
  uint64_t newBugTrials = 0, newCallFailures = 0, newDropTrials = 0;
  uint64_t newRepaidTrials = 0, newPcmBad = 0;
  for (int i = 0; i < trials; ++i) {
    const TrialResult o = runTrial(/*atomic=*/false, kLoopStart);
    if (!o.called) ++oldCallFailures;
    if (o.repaidFrames > 0) ++oldRepaidTrials;
    if (o.droppedFrames > 0) ++oldDropTrials;
    if (o.repaidFrames > 0 || o.droppedFrames > 0) ++oldBugTrials;
    if (o.droppedFrames > oldMaxDropped) oldMaxDropped = o.droppedFrames;

    const TrialResult n = runTrial(/*atomic=*/true, kLoopStart);
    if (!n.called) ++newCallFailures;
    if (n.repaidFrames > 0) ++newRepaidTrials;
    if (n.droppedFrames > 0) ++newDropTrials;
    if (n.repaidFrames > 0 || n.droppedFrames > 0) ++newBugTrials;
    if (!n.pcmContiguous) ++newPcmBad;
  }
  std::cout << "OLD restart+clearDebt+clearRepayment: trials=" << trials
            << " bugTrials=" << oldBugTrials
            << " repaidTrials=" << oldRepaidTrials
            << " dropTrials=" << oldDropTrials
            << " maxDroppedFrames=" << oldMaxDropped
            << " callFailures=" << oldCallFailures << "\n";
  std::cout << "NEW restartAndClearClockDebt:         trials=" << trials
            << " bugTrials=" << newBugTrials
            << " repaidTrials=" << newRepaidTrials
            << " dropTrials=" << newDropTrials
            << " pcmBad=" << newPcmBad
            << " callFailures=" << newCallFailures << "\n";
  const bool oldShowsBug = oldBugTrials > 0;
  const bool newClean = newBugTrials == 0 && newCallFailures == 0 &&
                        newPcmBad == 0;
  std::cout << "RESULT old_bug_reproduced=" << (oldShowsBug ? 1 : 0)
            << " new_clean=" << (newClean ? 1 : 0)
            << " -> " << ((newClean && oldShowsBug) ? "PASS" : "FAIL") << "\n";
  return (newClean && oldShowsBug) ? 0 : 1;
}
