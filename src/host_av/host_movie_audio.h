// Host movie audio decode (p74).
//
// The prepared movie pack stores H.264 video plus an AAC-LC 48 kHz stereo
// audio track in each MP4. This module decodes that track with the host FFmpeg
// CLI into an interleaved float AudioClip at the mixer rate (48 kHz stereo)
// so VideoPlayer's AudioClock (the r09 AudioMasterClock fed by MixerClockPump)
// and the movie's own audio are driven by the same samples.
//
// The PCM is owned by an immutable dg::audio::AudioClip; MovieAudioStream is
// a seekable AudioStream view used to (re)start a mixer voice at an arbitrary
// media position (play, resume, seek, loop restart).
#pragma once

#include <cstddef>
#include <cstdint>
#include <memory>
#include <string>

#include "dg/audio/audio_clip.hpp"
#include "dg/audio/audio_stream.hpp"

namespace dg::host_av {

struct HostMovieAudioDecodeOptions {
  std::string ffmpegPath = "ffmpeg";
  uint32_t sampleRate = 48000;
  uint16_t channels = 2;
};

// Decodes the first audio stream of `mp4Path` to s16le via ffmpeg and converts
// it to normalized float interleaved PCM in a new AudioClip. Returns false
// with *error set when the file has no audio track, ffmpeg fails, or the
// output is malformed.
bool decodeHostMovieAudioToClip(
    const std::string& mp4Path, const HostMovieAudioDecodeOptions& options,
    std::shared_ptr<const dg::audio::AudioClip>* out,
    std::string* error = nullptr);

// Seekable streaming view over a decoded movie AudioClip. readFrames() copies
// from the current frame position; rewind() restarts at frame 0 (used by the
// Mixer when a looping BGM-bus movie-audio voice reaches EOF).
class MovieAudioStream final : public dg::audio::AudioStream {
 public:
  MovieAudioStream(std::shared_ptr<const dg::audio::AudioClip> clip,
                   size_t startFrame = 0);
  ~MovieAudioStream() override = default;

  uint32_t sampleRate() const noexcept override;
  uint16_t channels() const noexcept override;
  size_t readFrames(float* dst, size_t frameCount) noexcept override;
  bool rewind() noexcept override;

  size_t positionFrames() const noexcept { return position_; }
  size_t frameCount() const noexcept;

 private:
  std::shared_ptr<const dg::audio::AudioClip> clip_;
  size_t position_ = 0;
};

// Loads a loose WAV file (PCM16/float32, mono/stereo) into an AudioClip at its
// native sample rate using dg::audio::readWavFile. Host-only helper used by
// tests and the CLI to verify converted WAV/PCM fixtures.
bool loadHostWavFileToClip(const std::string& wavPath,
                           std::shared_ptr<const dg::audio::AudioClip>* out,
                           std::string* error = nullptr);

}  // namespace dg::host_av
