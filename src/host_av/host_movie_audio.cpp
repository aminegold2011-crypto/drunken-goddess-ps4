// Host movie audio decode (p74). See host_movie_audio.h.
#include "host_av/host_movie_audio.h"

#include <algorithm>
#include <cmath>
#include <filesystem>
#include <limits>
#include <utility>
#include <vector>

#include "dg/audio/wav_io.hpp"
#include "video/host_mp4_source.h"

namespace dg::host_av {
namespace {

void setError(std::string* error, const std::string& message) {
  if (error != nullptr) *error = message;
}

}  // namespace

bool decodeHostMovieAudioToClip(
    const std::string& mp4Path, const HostMovieAudioDecodeOptions& options,
    std::shared_ptr<const dg::audio::AudioClip>* out, std::string* error) {
  if (out == nullptr) {
    setError(error, "decodeHostMovieAudioToClip: out is null");
    return false;
  }
  out->reset();
  std::error_code ec;
  if (!std::filesystem::is_regular_file(mp4Path, ec)) {
    setError(error, "movie audio: MP4 not found: " + mp4Path);
    return false;
  }
  if (options.sampleRate == 0 ||
      (options.channels != 1 && options.channels != 2)) {
    setError(error, "movie audio: invalid target spec");
    return false;
  }
  const std::string ffmpeg =
      options.ffmpegPath.empty() ? std::string("ffmpeg") : options.ffmpegPath;
  std::vector<std::string> argv = {
      ffmpeg,
      "-v", "error",
      "-nostdin",
      "-i", mp4Path,
      "-map", "0:a:0",
      "-vn", "-sn", "-dn",
      "-f", "s16le",
      "-ac", std::to_string(options.channels),
      "-ar", std::to_string(options.sampleRate),
      "pipe:1",
  };
  std::vector<uint8_t> bytes;
  int exitCode = -1;
  std::string procError;
  if (!dg::video::runHostProcessCapture(argv, &bytes, &exitCode, &procError)) {
    setError(error, "movie audio: " + procError);
    return false;
  }
  if (exitCode != 0) {
    setError(error, "movie audio: ffmpeg failed for " + mp4Path + " (exit " +
                        std::to_string(exitCode) +
                        "; the movie may have no audio track)");
    return false;
  }
  const size_t bytesPerFrame =
      static_cast<size_t>(options.channels) * sizeof(int16_t);
  if (bytes.empty() || (bytes.size() % bytesPerFrame) != 0) {
    setError(error, "movie audio: ffmpeg returned " +
                        std::to_string(bytes.size()) +
                        " bytes (not frame-aligned) for " + mp4Path);
    return false;
  }
  const size_t frames = bytes.size() / bytesPerFrame;
  const size_t sampleCount = frames * options.channels;
  std::vector<float> samples(sampleCount);
  const uint8_t* p = bytes.data();
  for (size_t i = 0; i < sampleCount; ++i) {
    const uint16_t lo = p[0];
    const uint16_t hi = p[1];
    const int16_t v = static_cast<int16_t>(lo | (hi << 8));
    samples[i] = static_cast<float>(v) / 32768.0f;
    p += 2;
  }
  try {
    auto clip = std::make_shared<const dg::audio::AudioClip>(
        std::move(samples), options.sampleRate, options.channels);
    *out = std::move(clip);
    return true;
  } catch (const std::exception& ex) {
    setError(error, std::string("movie audio: ") + ex.what());
    return false;
  }
}

MovieAudioStream::MovieAudioStream(
    std::shared_ptr<const dg::audio::AudioClip> clip, size_t startFrame)
    : clip_(std::move(clip)), position_(startFrame) {
  if (clip_ && position_ > clip_->frameCount()) {
    position_ = clip_->frameCount();
  }
}

uint32_t MovieAudioStream::sampleRate() const noexcept {
  return clip_ ? clip_->sampleRate() : 0;
}

uint16_t MovieAudioStream::channels() const noexcept {
  return clip_ ? clip_->channels() : 0;
}

size_t MovieAudioStream::frameCount() const noexcept {
  return clip_ ? clip_->frameCount() : 0;
}

size_t MovieAudioStream::readFrames(float* dst, size_t frameCount) noexcept {
  if (!clip_ || dst == nullptr || frameCount == 0) return 0;
  const size_t total = clip_->frameCount();
  if (position_ >= total) return 0;
  const size_t available = total - position_;
  const size_t n = std::min(frameCount, available);
  const uint16_t ch = clip_->channels();
  const float* src = clip_->data() + position_ * static_cast<size_t>(ch);
  std::copy(src, src + n * static_cast<size_t>(ch), dst);
  position_ += n;
  return n;
}

bool MovieAudioStream::rewind() noexcept {
  position_ = 0;
  return true;
}

bool loadHostWavFileToClip(const std::string& wavPath,
                           std::shared_ptr<const dg::audio::AudioClip>* out,
                           std::string* error) {
  if (out == nullptr) {
    setError(error, "loadHostWavFileToClip: out is null");
    return false;
  }
  out->reset();
  dg::audio::WavData wav;
  if (!dg::audio::readWavFile(wavPath, wav, error)) {
    return false;
  }
  if (wav.samples.empty() || wav.sampleRate == 0 ||
      (wav.channels != 1 && wav.channels != 2)) {
    setError(error, "WAV unsupported/empty: " + wavPath);
    return false;
  }
  try {
    auto clip = std::make_shared<const dg::audio::AudioClip>(
        std::move(wav.samples), wav.sampleRate, wav.channels);
    *out = std::move(clip);
    return true;
  } catch (const std::exception& ex) {
    setError(error, std::string("WAV clip: ") + ex.what());
    return false;
  }
}

}  // namespace dg::host_av
