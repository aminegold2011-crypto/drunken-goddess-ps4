// Monotonic platform timer abstraction for the A/V master clock (task r09).
//
// The master clock uses this timer for two things:
//   - measuring long-term drift between audio samples and platform time;
//   - interpolating/falling back to a platform timeline between audio callbacks
//     and during audio stalls/underruns.
//
// Production code uses SystemPlatformTimer (dg::platform::monotonicNanos()).
// Deterministic host tests inject ManualPlatformTimer (or a custom fake).
#pragma once

namespace dg::avsync {

class PlatformTimer {
 public:
  virtual ~PlatformTimer() = default;

  // Monotonic time in seconds from an arbitrary process-stable epoch. Must be
  // finite and non-decreasing. Called from the control/presentation thread.
  virtual double nowSeconds() const = 0;
};

// Default implementation backed by dg::platform::monotonicNanos().
class SystemPlatformTimer final : public PlatformTimer {
 public:
  double nowSeconds() const override;
};

// Deterministic manual clock for host tests and offline tools.
class ManualPlatformTimer final : public PlatformTimer {
 public:
  explicit ManualPlatformTimer(double startSeconds = 0.0) noexcept;

  double nowSeconds() const override;
  void setNow(double seconds) noexcept;
  void advance(double deltaSeconds) noexcept;
  void reset(double seconds = 0.0) noexcept;

 private:
  double nowSeconds_ = 0.0;  // NOLINT(readability-identifier-naming)
};

}  // namespace dg::avsync
