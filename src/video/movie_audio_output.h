// Movie audio output path for PS4 playback (fix05, agent-10).
//
// Bridges decoded movie PCM (48 kHz stereo signed 16-bit, delivered by an
// Mp4Demuxer + AAC decoder backed MovieAudioPcmSource) to the sceAudioOut
// device timeline (Ps4AudioOutClock) and to the production PS4 audio runtime
// callback (dg::audio::Ps4AudioRuntime::openWithCallback).
//
// Responsibilities:
//   * grain assembly: pull exactly `grainFrames` (256) decoded stereo frames
//     per sceAudioOut block, zero-padding on decoder starvation / tail;
//   * encoder priming trim: drop the first `primingTrimFrames` decoded frames
//     after restart(t, applyPrimingTrim=true). The prepared uniform720 movie
//     pack carries an audio edit-list (elst) with media_time=1024 on 84/85
//     tracks, so replaying those without trimming shifts the audio 21.33 ms
//     late; originals have editMediaTime=0 and set primingTrimFrames=0;
//   * underrun repayment: Ps4AudioOutClock::submitGrain() returns the number
//     of decoded frames to drop on the next grain (16 of 256 while debt is
//     outstanding). The feeder drops them from the decoded stream before
//     filling the next grain so the audio content cursor re-locks to the
//     device timeline;
//   * pause: when the attached clock is available but not playing the feeder
//     emits silence, consumes no PCM and reports the grain to the clock
//     (counted as a paused grain, device timeline frozen);
//   * seek/restart: repositions the PCM source, clears pending repayment and
//     re-arms (or skips) the priming trim;
//   * float bridge: converts the S16 stereo grain to interleaved float for
//     Ps4AudioRuntime's AudioRenderCallback using the same [-1, 1] scale as
//     dg::audio::convertPcm16ToFloat (v / 32767) so floatToPcm16() in the
//     backend round-trips every sample except -32768 (saturates at -32767,
//     1 LSB).
//
// Threading: the audio callback thread calls renderGrain()/renderFloat();
// the game thread calls restart()/seek()/setSource()/clearRepayment() and
// reads stats(). All shared state is guarded by a tiny spin lock held for the
// duration of one grain (a few microseconds; no allocation, locks, I/O or
// logging inside the render path beyond the spin lock).
#pragma once

#include <atomic>
#include <cstddef>
#include <cstdint>
#include <string>

#include "ps4_audio_clock.h"

namespace dg::video {

inline constexpr uint32_t kMovieAudioSampleRate = 48000;
inline constexpr uint32_t kMovieAudioChannels = 2;
inline constexpr uint32_t kMovieAudioDefaultGrainFrames = 256;
inline constexpr uint32_t kMovieAudioMaxGrainFrames = 2048;

// Pull source of decoded movie audio: interleaved signed 16-bit stereo frames
// at 48 kHz (L,R,L,R,...). Implementations wrap Mp4Demuxer + AacDecoder and
// own decoder state; seekTo() flushes and repositions to `mediaSeconds` in
// the movie timeline (demuxer edit-list applied by the source as appropriate).
class MovieAudioPcmSource {
 public:
  virtual ~MovieAudioPcmSource() = default;

  // Repositions the decoded stream to `mediaSeconds` (0 = movie start).
  // Returns false and fills *error on failure.
  virtual bool seekTo(double mediaSeconds, std::string* error) = 0;

  // Reads up to `maxFrames` stereo frames into dstStereo (2*maxFrames int16
  // samples). Returns the number of frames written. Returning 0 with
  // atEnd()==false means temporary starvation; returning 0 with
  // atEnd()==true means end of stream.
  virtual size_t readPcm(int16_t* dstStereo, size_t maxFrames) = 0;

  // True once no more decoded PCM will be produced without a seekTo().
  virtual bool atEnd() const = 0;
};

struct MovieAudioGrainConfig {
  // PS4 AudioOut device rate; the feeder does no rate conversion.
  uint32_t sampleRate = kMovieAudioSampleRate;
  // Decoded stereo frames per sceAudioOut grain (256 = nominal device grain).
  uint32_t grainFrames = kMovieAudioDefaultGrainFrames;
  // Decoder priming frames dropped after a start/replay restart (0 for
  // originals with editMediaTime=0; 1024 for the prepared uniform720 pack).
  uint32_t primingTrimFrames = 0;
};

struct MovieAudioGrainFeederStats {
  uint64_t grainsRendered = 0;      // active grains (incl. starved/partial)
  uint64_t fullGrains = 0;          // content == frames
  uint64_t partialGrains = 0;       // 0 < content < frames (tail/starvation)
  uint64_t starvedGrains = 0;       // content == 0 (active, not paused)
  uint64_t pausedGrains = 0;        // clock available but not playing
  uint64_t framesRendered = 0;      // device frames emitted (incl. silence)
  uint64_t contentFrames = 0;       // decoded PCM frames delivered
  uint64_t silenceFrames = 0;       // zero padding frames delivered
  uint64_t primingFramesTrimmed = 0;
  uint64_t repayFramesDropped = 0;
  uint64_t pendingRepayFrames = 0;
  uint64_t eofGrains = 0;           // grains rendered while source atEnd()
  uint64_t restarts = 0;
  uint64_t seeks = 0;
};

class MovieAudioGrainFeeder final {
 public:
  explicit MovieAudioGrainFeeder(const MovieAudioGrainConfig& config = {});
  ~MovieAudioGrainFeeder();

  MovieAudioGrainFeeder(const MovieAudioGrainFeeder&) = delete;
  MovieAudioGrainFeeder& operator=(const MovieAudioGrainFeeder&) = delete;

  // Validates sampleRate==48000, grainFrames 1..2048, primingTrimFrames
  // <= 2*sampleRate. On failure keeps the previous configuration.
  bool configure(const MovieAudioGrainConfig& config,
                 std::string* error = nullptr);
  MovieAudioGrainConfig config() const noexcept;

  // Attaches a non-owning PCM source. Resets pending repayment and priming
  // trim; stats stay cumulative. Passing nullptr detaches.
  bool setSource(MovieAudioPcmSource* source, std::string* error = nullptr);
  bool hasSource() const noexcept;

  // Repositions the source to `mediaSeconds` (calls source->seekTo), clears
  // pending repayment and arms the priming trim when applyPrimingTrim is
  // true. Safe to call from the game thread while the audio thread renders
  // (the audio thread waits for the source seek to finish).
  bool restart(double mediaSeconds, bool applyPrimingTrim = true,
               std::string* error = nullptr);
  // Mid-stream seek: restart(mediaSeconds, applyPrimingTrim=false).
  bool seek(double mediaSeconds, std::string* error = nullptr);
  // Mid-stream seek that also resets the device clock epoch (clock->onSeek)
  // under the same feeder lock as source->seekTo(). Audio grains therefore
  // observe either the old source+epoch or the new source+epoch, never the
  // new source with the old epoch (which would drop newly rendered content
  // frames from the device timeline and offset audio from the clock).
  bool seekAndResetClock(double mediaSeconds, Ps4AudioOutClock* clock,
                         std::string* error = nullptr);
  // Loop-wrap restart: repositions the source like restart(mediaSeconds,
  // applyPrimingTrim) AND clears any device underrun debt (clock->clearDebt())
  // under the same feeder lock. The audio thread therefore cannot render a
  // new-lap grain while old-lap debt is still live (clock.repaidFrames) or
  // inherit a pending repayment drop for the next new-lap grain. Does not
  // reset the clock timeline (no onSeek): the loop timeline stays monotonic.
  bool restartAndClearClockDebt(double mediaSeconds, bool applyPrimingTrim,
                                Ps4AudioOutClock* clock,
                                std::string* error = nullptr);
  // Drops any pending repayment (call together with clock.onSeek()).
  void clearRepayment() noexcept;

  // Renders one device grain into dstStereo (2*frames int16 samples).
  // frames must be 1..kMovieAudioMaxGrainFrames (production: grainFrames).
  // Returns the number of decoded content frames written (0..frames).
  uint32_t renderGrain(int16_t* dstStereo, uint32_t frames,
                       Ps4AudioOutClock* clock) noexcept;

  // Ps4AudioRuntime render callback bridge: renders `frames` stereo frames as
  // interleaved float in [-1, 1], splitting into config().grainFrames chunks
  // (each chunk is one grain submitted to `clock`).
  void renderFloat(float* dstStereo, size_t frames,
                   Ps4AudioOutClock* clock) noexcept;

  MovieAudioGrainFeederStats stats() const noexcept;
  void resetStats() noexcept;
  bool atEnd() const noexcept;

 private:
  void lock() const noexcept;
  void unlock() const noexcept;
  uint32_t renderGrainLocked(int16_t* dstStereo, uint32_t frames,
                             Ps4AudioOutClock* clock) noexcept;

  mutable std::atomic<bool> lock_{false};
  MovieAudioGrainConfig config_;
  MovieAudioPcmSource* source_ = nullptr;
  uint32_t trimRemaining_ = 0;
  uint32_t pendingRepay_ = 0;
  MovieAudioGrainFeederStats stats_;
  int16_t dropScratch_[1024 * kMovieAudioChannels];
  int16_t grainScratch_[kMovieAudioMaxGrainFrames * kMovieAudioChannels];
};

// Convenience user pointer for dg::audio::Ps4AudioRuntime::openWithCallback():
//   MovieAudioRuntimeCallback binding{&feeder, &clock};
//   runtime.openWithCallback(AudioSpec{48000, 2},
//                            &MovieAudioRuntimeCallback::trampoline, &binding);
struct MovieAudioRuntimeCallback {
  MovieAudioGrainFeeder* feeder = nullptr;
  Ps4AudioOutClock* clock = nullptr;

  static void trampoline(void* user, float* interleavedStereo,
                         size_t frames) noexcept;
};

}  // namespace dg::video
