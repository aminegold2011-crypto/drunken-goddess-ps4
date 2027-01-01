// Production movie audio playback chain for PS4 (task fix05, agent-43).
//
// Wires the pieces delivered for fix05 into the runtime:
//
//   Mp4MovieAudioPcmSource            (src/video/mp4_movie_audio_source.*)
//     Mp4Demuxer + FDK-AAC wrapper; presents the movie timeline directly
//     (head trim outputDelay + audio edit-list media_time applied by the
//     source, clip / zero-pad to the track presentation duration, seek
//     reproduces the continuous decode bit-exactly)
//        |
//        v
//   MovieAudioGrainFeeder             (src/video/movie_audio_output.*)
//     256-frame grains, pause gating and underrun repayment via
//     Ps4AudioOutClock::submitGrain, float bridge for Ps4AudioRuntime
//     openWithCallback. primingTrimFrames stays 0 because the PCM source
//     already trims the decoder delay and edit list at the head.
//        |
//        v
//   Ps4AudioRuntime callback (openWithCallback) -> sceAudioOut device
//
// VideoService owns one MovieAudioPlayback and drives prepare()/start()/
// seek()/stop() from its preload/play/seek/stop lifecycle when
// VideoServiceConfig::movieAudioEnabled is set. The audio thread renders
// through renderFloat() (no allocation, no I/O under the feeder lock).
//
// Threading: prepare()/stop()/start()/seek()/setClock() run on the game
// thread; renderFloat() runs on the audio thread. The feeder serializes PCM
// source access internally; attached_/clock_ are atomics.
#pragma once

#include <atomic>
#include <cstddef>
#include <cstdint>
#include <string>

#include "video/movie_audio_output.h"
#include "video/mp4_movie_audio_source.h"
#include "video/ps4_audio_clock.h"

namespace dg::runtime {

class MovieAudioPlayback {
 public:
  // PS4 AudioOut grain used for clock accounting and callback chunking.
  static constexpr uint32_t kGrainFrames =
      dg::video::kMovieAudioDefaultGrainFrames;  // 256

  MovieAudioPlayback();
  ~MovieAudioPlayback();

  MovieAudioPlayback(const MovieAudioPlayback&) = delete;
  MovieAudioPlayback& operator=(const MovieAudioPlayback&) = delete;

  // Opens `mp4Path`, requires an AAC-LC 48 kHz stereo track and attaches the
  // PCM source to the feeder. Any previously prepared source is detached and
  // closed first. On failure the playback stays stopped and *error explains
  // why (never silently falls back to silence).
  bool prepare(const std::string& mp4Path, std::string* error = nullptr);

  // Detaches and closes the PCM source. Safe to call from the game thread
  // while the audio thread renders (waits for an in-flight grain).
  void stop() noexcept;

  bool isPrepared() const noexcept {
    return attached_.load(std::memory_order_acquire);
  }
  bool attached() const noexcept {
    return attached_.load(std::memory_order_acquire);
  }
  const std::string& path() const noexcept { return path_; }
  const std::string& lastError() const noexcept { return lastError_; }

  // Clock used for pause gating and device grain submission. Set once by the
  // owner before rendering starts (VideoService sets its Ps4AudioOutClock).
  void setClock(dg::video::Ps4AudioOutClock* clock) noexcept {
    clock_.store(clock, std::memory_order_release);
  }
  dg::video::Ps4AudioOutClock* clock() const noexcept {
    return clock_.load(std::memory_order_acquire);
  }

  // Start / replay from the beginning: feeder.restart(mediaSeconds, false).
  // Clears pending underrun repayment and re-arms the source (no priming trim
  // here; the PCM source applies the full head trim itself).
  bool start(double mediaSeconds = 0.0, std::string* error = nullptr);
  // Mid-stream seek: feeder.seek(mediaSeconds) (= restart with no priming
  // trim); call together with clock onSeek (VideoService::seek does).
  bool seek(double mediaSeconds, std::string* error = nullptr);
  // Atomic mid-stream seek for the shared device clock: repositions the PCM
  // source and resets `clock`'s epoch (onSeek) under one feeder critical
  // section, so the audio callback cannot render a grain of new-position PCM
  // into the old clock epoch (or inherit old-epoch repayment debt).
  bool seekAndResetClock(double mediaSeconds,
                         dg::video::Ps4AudioOutClock* clock,
                         std::string* error = nullptr);
  // Atomic mid-stream restart for the shared device clock (loop wrap):
  // repositions the source and clears the clock's previous-lap underrun debt
  // (clock->clearDebt()) under one feeder critical section. The clock
  // timeline is not reset; the caller keeps the loop timeline monotonic.
  bool startAndClearClockDebt(double mediaSeconds,
                              dg::video::Ps4AudioOutClock* clock,
                              std::string* error = nullptr);
  // Clears pending underrun repayment (for callers that seek the clock
  // without repositioning the source).
  void clearRepayment() noexcept;

  // Audio-thread render entry: fills dstStereo (frames * 2 interleaved float
  // in [-1, 1]) from the feeder, gated/submitted to clock(). Renders silence
  // when no source is attached or when a clock is set but unavailable (audio
  // device not anchored/open: no PCM is consumed). When the clock is available
  // but not playing the feeder emits silence without consuming PCM (paused
  // grains).
  void renderFloat(float* dstStereo, size_t frames) noexcept;

  dg::video::MovieAudioGrainFeeder& feeder() noexcept { return feeder_; }
  const dg::video::MovieAudioGrainFeeder& feeder() const noexcept {
    return feeder_;
  }
  dg::video::Mp4MovieAudioPcmSource& source() noexcept { return source_; }
  const dg::video::Mp4MovieAudioPcmSource& source() const noexcept {
    return source_;
  }

  dg::video::MovieAudioGrainFeederStats stats() const noexcept {
    return feeder_.stats();
  }
  bool atEnd() const noexcept { return feeder_.atEnd(); }
  double durationSeconds() const noexcept { return durationSeconds_; }
  uint64_t presentedFrames() const noexcept {
    return presentedFrames_.load(std::memory_order_acquire);
  }
  uint32_t sampleRate() const noexcept {
    return dg::video::kMovieAudioSampleRate;
  }

 private:
  dg::video::Mp4MovieAudioPcmSource source_;
  dg::video::MovieAudioGrainFeeder feeder_;
  std::atomic<bool> attached_{false};
  std::atomic<dg::video::Ps4AudioOutClock*> clock_{nullptr};
  std::atomic<uint64_t> presentedFrames_{0};
  std::string path_;
  std::string lastError_;
  double durationSeconds_ = 0.0;
};

// Adds `frames` stereo frames of decoded movie audio (from `movie`, which may
// be null or unprepared) into the interleaved stereo float buffer `dstStereo`
// already holding the mixer output, clamping each sample to [-1, 1]. The movie
// is rendered in 256-frame grain chunks (`MovieAudioPlayback::kGrainFrames`)
// so every chunk is one device grain on the movie clock. Audio-thread safe;
// no allocation. Used by the PS4 runtime audio callback
// (ps4_runtime_ports.cpp) and host-tested against real original movies.
void mixMovieAudio(MovieAudioPlayback* movie, float* dstStereo,
                   size_t frames) noexcept;

}  // namespace dg::runtime
