#pragma once

#include "dg/audio/audio_backend.hpp"
#include "dg/audio/wav_io.hpp"

#include <cstdint>
#include <string>
#include <vector>

namespace dg::audio {

struct WavFileBackendConfig {
  std::string path;                       // output .wav path
  SampleFormat format = SampleFormat::Int16; // Int16 = PCM16 WAV, Float32 = IEEE float WAV
  AudioSpec spec{kMixSampleRate, kMixChannels}; // must be 48 kHz stereo unless overridden deliberately
  size_t blockFrames = kDefaultBlockFrames;     // callback block size used by renderOffline()
};

// Host WAV file backend for deterministic offline tests and reference renders.
// Implements the AudioBackend contract: open() binds the render callback and writes the
// WAV header, start() arms rendering, renderOffline(frames) pulls the callback in
// blockFrames chunks and writes them, and stop() patches the WAV header and closes it.
class WavFileBackend final : public AudioBackend {
public:
  explicit WavFileBackend(WavFileBackendConfig config);
  ~WavFileBackend() override;

  WavFileBackend(const WavFileBackend&) = delete;
  WavFileBackend& operator=(const WavFileBackend&) = delete;
  WavFileBackend(WavFileBackend&&) = delete;
  WavFileBackend& operator=(WavFileBackend&&) = delete;

  AudioBackendInfo info() const override;
  bool open(const AudioSpec& spec, AudioRenderCallback callback, void* user,
            std::string* error = nullptr) override;
  bool start() override;
  void stop() override;
  void close() override;
  bool isRunning() const override;
  AudioBackendStatus status() const override;

  // Offline pump: renders exactly `frames` stereo frames by invoking the callback in
  // chunks of at most blockFrames. Requires open() + start(); returns false on I/O error.
  bool renderOffline(uint64_t frames, std::string* error = nullptr);

  const WavFileBackendConfig& config() const noexcept { return config_; }

private:
  WavFileBackendConfig config_;
  WavStreamWriter writer_;
  AudioRenderCallback callback_ = nullptr;
  void* user_ = nullptr;
  AudioBackendStatus status_{};
  std::vector<float> floatBlock_;
  std::vector<int16_t> int16Block_;
};

} // namespace dg::audio
