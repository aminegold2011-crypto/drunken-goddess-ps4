// Adapter between dg::avsync::AudioMasterClock and the d11 VideoPlayer
// AudioClock contract (src/video/audio_clock.h).
//
// Semantics:
//  - available(): audio clock enabled (useAudioMaster && audio track present).
//    When false the d11 player falls back to its internal wall clock.
//  - isPlaying(): enabled && audio available && master clock running. While the
//    master clock is in platform-timer fallback (stall/underrun) it is still
//    running and presentationTimeSeconds() keeps advancing monotonically, so
//    the player stays on the master clock and does not apply a second fallback.
//  - mediaTimeSeconds(): smoothed, drift-corrected presentation timeline in
//    media seconds. Includes elapsed content time across clip loops.
//  - onSeek(seconds): opens a new master-clock epoch at `seconds` (preserves
//    running state), called by VideoPlayer on open/seek/replay.
#pragma once

#include "audio_clock.h"
#include "avsync/audio_master_clock.h"

namespace dg::avsync {

class VideoAudioClockBridge final : public dg::video::AudioClock {
 public:
  VideoAudioClockBridge(AudioMasterClock* clock, bool enabled) noexcept;

  void setEnabled(bool enabled) noexcept { enabled_ = enabled; }
  bool enabled() const noexcept { return enabled_; }

  bool available() const override;
  bool isPlaying() const override;
  double mediaTimeSeconds() const override;
  void onSeek(double mediaSeconds) override;

 private:
  AudioMasterClock* clock_ = nullptr;
  bool enabled_ = false;
};

}  // namespace dg::avsync
