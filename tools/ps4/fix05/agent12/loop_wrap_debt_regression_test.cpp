// fix05 agent-12 round 2: standalone host regression for looped movie audio
// after an audio-clock loop wrap (Ps4AudioOutClock + MovieAudioGrainFeeder).
//
// Built directly from the production units:
//   src/video/ps4_audio_clock.cpp
//   src/video/movie_audio_output.cpp
// with a deterministic in-memory PCM ramp source (no FDK-AAC / OpenH264
// dependency), so the loop timeline math can be verified on any host:
//
//   g++ -std=c++17 -O2 -I src
//       tools/ps4/fix05/agent12/loop_wrap_debt_regression_test.cpp
//       src/video/ps4_audio_clock.cpp src/video/movie_audio_output.cpp
//       -o loop_wrap_debt_regression_test.exe
//
// Scenario (VideoService::update loop-wrap path):
//   * video duration D = 47872 frames (0.997333 s @ 48 kHz, 187 grains)
//   * audio track length A = D - 2400 frames (50 ms shorter than video, so
//     the last lap tail underruns into silence and creates clock debt)
//   * the video tick detects the wrap epsilon = 512 frames (2 grains) past
//     the loop boundary; VideoPlayer reports clip-local position = epsilon.
//
// OLD VideoService::update called movieAudio_.start(0.0) and left the clock
// debt untouched: the new lap's PCM starts at frame 0 while video is already
// at frame epsilon, and the previous lap's debt makes the feeder drop frames
// at the head of the new lap, pushing audio up to (D - A) frames AHEAD of
// video for the rest of the lap.
// NEW VideoService::update restarts at player_.positionSeconds() (epsilon)
// and calls Ps4AudioOutClock::clearDebt() + MovieAudioPlayback::clearRepayment();
// PCM content position then tracks clock-local video position exactly.

#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <string>

#include "video/movie_audio_output.h"
#include "video/ps4_audio_clock.h"

namespace {

constexpr uint32_t kRate = 48000;
constexpr uint32_t kGrain = 256;
constexpr uint64_t kDuration = 47872;      // 187 grains exactly
constexpr uint64_t kAudioFrames = 45472;   // 50 ms shorter than video
constexpr uint64_t kWrapEpsilon = 512;     // 2 grains past the boundary
constexpr int kLap2Grains = 150;           // 0.8 s into the new lap

// Deterministic PCM source: frame index -> int16 ramp (L == R).
class RampPcmSource final : public dg::video::MovieAudioPcmSource {
 public:
  explicit RampPcmSource(uint64_t totalFrames) : total_(totalFrames) {}

  bool seekTo(double mediaSeconds, std::string* error) override {
    if (!(mediaSeconds >= 0.0)) {
      if (error != nullptr) *error = "negative seek";
      return false;
    }
    uint64_t frame =
        static_cast<uint64_t>(std::llround(mediaSeconds * kRate));
    if (frame > total_) frame = total_;
    cursor_ = frame;
    return true;
  }

  size_t readPcm(int16_t* dstStereo, size_t maxFrames) override {
    size_t n = 0;
    while (n < maxFrames && cursor_ < total_) {
      const int16_t v = static_cast<int16_t>(cursor_ & 0x7fff);
      dstStereo[n * 2] = v;
      dstStereo[n * 2 + 1] = v;
      ++cursor_;
      ++n;
    }
    return n;
  }

  bool atEnd() const override { return cursor_ >= total_; }
  uint64_t cursor() const { return cursor_; }
  uint64_t total() const { return total_; }

 private:
  uint64_t total_ = 0;
  uint64_t cursor_ = 0;
};

struct LapResult {
  int grainsMeasured = 0;
  int64_t minErrorFrames = 0;
  int64_t maxErrorFrames = 0;
  int64_t finalErrorFrames = 0;
  uint32_t debtAtWrap = 0;
  uint32_t debtAfterLap = 0;
  uint64_t hwAtWrap = 0;
  uint64_t hwAfterLap = 0;
  bool rampValuesMatch = true;
};

// Simulates one full first lap feeding grains until the video tick sees
// hardwareFrames == D + epsilon, then measures kLap2Grains grains of lap 2.
// restartAtZero=true is the old VideoService behaviour; false is the fix.
LapResult runLap(const char* label, bool restartAtZero) {
  dg::video::Ps4AudioOutClockConfig cfg;
  cfg.sampleRate = kRate;
  cfg.nominalGrainFrames = kGrain;
  cfg.maxDebtFrames = 24000;
  cfg.repayFramesPerGrain = 16;
  dg::video::Ps4AudioOutClock clock(cfg);
  std::string error;
  clock.anchor(0.0);
  clock.setPlaying(true);

  RampPcmSource source(kAudioFrames);
  dg::video::MovieAudioGrainConfig gcfg;
  gcfg.sampleRate = kRate;
  gcfg.grainFrames = kGrain;
  gcfg.primingTrimFrames = 0;
  dg::video::MovieAudioGrainFeeder feeder(gcfg);
  feeder.setSource(&source, &error);
  feeder.restart(0.0, false, &error);

  int16_t pcm[kGrain * 2];
  // Lap 1: feed until clock reaches D + epsilon (the wrap tick).
  const uint64_t wrapHw = kDuration + kWrapEpsilon;
  uint64_t grains = 0;
  while (clock.hardwareFrames() < wrapHw) {
    feeder.renderGrain(pcm, kGrain, &clock);
    ++grains;
    if (grains > 1000) {
      std::printf("FAIL %s: lap 1 did not reach wrap\n", label);
      std::exit(1);
    }
  }
  LapResult out;
  out.hwAtWrap = clock.hardwareFrames();
  out.debtAtWrap = clock.debtFrames();

  // ---- The loop-wrap action under test -----------------------------------
  const double localSeconds =
      static_cast<double>(clock.hardwareFrames() - kDuration) / kRate;
  if (restartAtZero) {
    // OLD VideoService::update: movieAudio_.start(0.0); no clearDebt().
    feeder.restart(0.0, false, &error);
  } else {
    // NEW VideoService::update: start(player_.positionSeconds()) then
    // ps4AudioClock_.clearDebt() and movieAudio_.clearRepayment().
    feeder.restart(localSeconds, false, &error);
    clock.clearDebt();
    feeder.clearRepayment();
  }
  // ------------------------------------------------------------------------

  const uint64_t boundary = kDuration;  // clock-local 0 of the new lap
  for (int i = 0; i < kLap2Grains; ++i) {
    const uint64_t hw0 = clock.hardwareFrames();
    const int64_t clockLocal =
        static_cast<int64_t>(hw0 - boundary);  // video local frames
    const uint64_t statsBefore = feeder.stats().contentFrames;
    const uint64_t cursorBefore = source.cursor();
    const uint32_t content = feeder.renderGrain(pcm, kGrain, &clock);
    const uint64_t statsAfter = feeder.stats().contentFrames;
    const uint64_t consumed = statsAfter - statsBefore;
    // First PCM frame carried by this grain: the fill reads sequentially after
    // any repayment drops, so cursorAfter - consumed is the first content frame.
    const int64_t firstContent =
        static_cast<int64_t>(source.cursor() - consumed);
    const int64_t err = firstContent - clockLocal;
    if (i == 0 || err < out.minErrorFrames) out.minErrorFrames = err;
    if (i == 0 || err > out.maxErrorFrames) out.maxErrorFrames = err;
    out.finalErrorFrames = err;
    ++out.grainsMeasured;
    // The ramp sample must encode the expected first content frame.
    if (content > 0) {
      const int64_t decoded = static_cast<int16_t>(pcm[0]);
      if (decoded != (firstContent & 0x7fff)) {
        out.rampValuesMatch = false;
      }
    }
    // Cross-check source cursor bookkeeping against consumption.
    if (source.cursor() < cursorBefore + consumed) {
      out.rampValuesMatch = false;
    }
  }
  out.debtAfterLap = clock.debtFrames();
  out.hwAfterLap = clock.hardwareFrames();
  std::printf(
      "%s: wrap_hw=%llu eps_frames=%llu debt_at_wrap=%u local=%.6fs | "
      "lap2 grains=%d err_frames[min=%lld max=%lld final=%lld] "
      "(%.2f..%.2f ms) debt_after=%u ramp_ok=%d\n",
      label, static_cast<unsigned long long>(out.hwAtWrap),
      static_cast<unsigned long long>(out.hwAtWrap - kDuration),
      out.debtAtWrap, localSeconds, out.grainsMeasured,
      static_cast<long long>(out.minErrorFrames),
      static_cast<long long>(out.maxErrorFrames),
      static_cast<long long>(out.finalErrorFrames),
      out.minErrorFrames * 1000.0 / kRate, out.maxErrorFrames * 1000.0 / kRate,
      out.debtAfterLap, out.rampValuesMatch ? 1 : 0);
  return out;
}

// Direct unit checks for the new Ps4AudioOutClock::clearDebt() primitive:
// clears debt without disturbing the device timeline or anchoring.
bool checkClearDebtPrimitive() {
  dg::video::Ps4AudioOutClockConfig cfg;
  cfg.sampleRate = kRate;
  cfg.nominalGrainFrames = kGrain;
  cfg.maxDebtFrames = 24000;
  cfg.repayFramesPerGrain = 16;
  dg::video::Ps4AudioOutClock clock(cfg);
  clock.anchor(0.0);
  clock.setPlaying(true);
  // Advance 10 full grains, then one starved grain (adds 256 frames debt).
  for (int i = 0; i < 10; ++i) {
    (void)clock.submitGrain(kGrain, kGrain);
  }
  const double tBefore = clock.mediaTimeSeconds();
  const uint64_t hwBefore = clock.hardwareFrames();
  (void)clock.submitGrain(kGrain, 0);  // underrun: pad 256 -> debt 256
  const uint32_t debt = clock.debtFrames();
  const uint64_t repayBefore = clock.submitGrain(kGrain, kGrain);
  // Note: the grain above already repaid 16 frames of the 256 debt.
  clock.clearDebt();
  const uint32_t debtAfterClear = clock.debtFrames();
  const double tAfter = clock.mediaTimeSeconds();
  const uint64_t hwAfter = clock.hardwareFrames();
  const uint32_t repayAfterClear = clock.submitGrain(kGrain, kGrain);
  const bool ok = debt == kGrain && repayBefore == 16 && debtAfterClear == 0 &&
                  repayAfterClear == 0 && hwAfter == hwBefore + 2 * kGrain &&
                  std::fabs(tAfter - tBefore - (2.0 * kGrain) / kRate) < 1e-12 &&
                  clock.available() && clock.playing();
  std::printf(
      "clearDebt primitive: debt_after_underrun=%u repay_before=%u "
      "debt_after_clear=%u repay_after_clear=%u hw_delta=%llu "
      "t_delta=%.9fs available=%d playing=%d -> %s\n",
      static_cast<unsigned>(debt), static_cast<unsigned>(repayBefore),
      static_cast<unsigned>(debtAfterClear),
      static_cast<unsigned>(repayAfterClear),
      static_cast<unsigned long long>(hwAfter - hwBefore), tAfter - tBefore,
      clock.available() ? 1 : 0, clock.playing() ? 1 : 0, ok ? "PASS" : "FAIL");
  return ok;
}

}  // namespace

int main() {
  std::printf(
      "fix05 agent-12 loop-wrap A/V parity regression (clock+feeder real "
      "units): rate=%u grain=%u duration_frames=%llu audio_frames=%llu "
      "tail_deficit=%lld frames (%.1f ms)\n",
      kRate, kGrain, static_cast<unsigned long long>(kDuration),
      static_cast<unsigned long long>(kAudioFrames),
      static_cast<long long>(kDuration - kAudioFrames),
      (kDuration - kAudioFrames) * 1000.0 / kRate);

  const LapResult oldWay = runLap("OLD start(0.0)+keepDebt", true);
  const LapResult newWay =
      runLap("NEW start(local)+clearDebt", false);
  const bool primitiveOk = checkClearDebtPrimitive();

  const bool newAligned = newWay.minErrorFrames == 0 &&
                          newWay.maxErrorFrames == 0 &&
                          newWay.finalErrorFrames == 0 &&
                          newWay.debtAfterLap == 0 && newWay.rampValuesMatch;
  const bool oldBroken =
      oldWay.minErrorFrames < 0 &&
      oldWay.maxErrorFrames > 0 &&  // overtakes video after debt repayment
      oldWay.debtAtWrap == (kDuration + kWrapEpsilon) - kAudioFrames;
  const bool timelineMonotonic =
      newWay.hwAtWrap == kDuration + kWrapEpsilon &&
      newWay.hwAfterLap == kDuration + kWrapEpsilon + kLap2Grains * kGrain;

  std::printf(
      "RESULT: new_aligned=%d old_broken=%d clearDebt_primitive=%d "
      "timeline_monotonic=%d -> %s\n",
      newAligned ? 1 : 0, oldBroken ? 1 : 0, primitiveOk ? 1 : 0,
      timelineMonotonic ? 1 : 0,
      (newAligned && oldBroken && primitiveOk && timelineMonotonic) ? "PASS"
                                                                    : "FAIL");
  if (!newAligned || !primitiveOk || !timelineMonotonic) return 1;
  // oldBroken documents the defect being fixed; the regression itself checks
  // the new behaviour + primitive. Fail if the defect signature disappeared
  // (scenario no longer reproduces the old bug).
  return oldBroken ? 0 : 2;
}
