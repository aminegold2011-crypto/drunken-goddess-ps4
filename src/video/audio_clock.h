// Audio clock abstraction for A/V sync.
//
// Contract:
//  - mediaTimeSeconds() is the audio renderer's authoritative timeline for the
//    current playback epoch. It starts at the seek/open position, advances
//    monotonically while audio is playing, and INCLUDES elapsed content time
//    across loop repetitions (e.g. duration=10s, one loop, 12s rendered =>
//    clock reads 12s). A backend may equivalently report samples rendered /
//    sampleRate plus the epoch start offset.
//  - onSeek(seconds) is called when the player seeks/replays. The backend
//    repositions its audio cursor and subsequent mediaTimeSeconds() values are
//    relative to the new epoch start (i.e. start at `seconds`).
//  - available()==false or isPlaying()==false tells the player to fall back to
//    its internal wall clock.
#pragma once

namespace dg::video {

class AudioClock {
 public:
  virtual ~AudioClock() = default;
  virtual bool available() const = 0;
  virtual bool isPlaying() const = 0;
  virtual double mediaTimeSeconds() const = 0;
  virtual void onSeek(double /*mediaSeconds*/) {}
};

// Simple host audio clock: callers (audio mixer / tests) advance it by rendered
// audio durations. It never wraps at clip end; it reports the epoch timeline.
class HostAudioClock final : public AudioClock {
 public:
  HostAudioClock() = default;

  void setAvailable(bool value) noexcept { available_ = value; }
  void setPlaying(bool value) noexcept { playing_ = value; }
  void setMediaTime(double seconds) noexcept { mediaTimeSeconds_ = seconds; }
  // Adds rendered audio time. Ignored unless available() && isPlaying().
  void advance(double deltaSeconds) noexcept;
  void reset(double seconds = 0.0) noexcept;

  void onSeek(double mediaSeconds) override;

  bool available() const override { return available_; }
  bool isPlaying() const override { return playing_; }
  double mediaTimeSeconds() const override { return mediaTimeSeconds_; }

 private:
  bool available_ = true;
  bool playing_ = false;
  double mediaTimeSeconds_ = 0.0;
};

}  // namespace dg::video
