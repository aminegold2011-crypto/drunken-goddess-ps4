#include "dg/audio/wav_backend.hpp"

#include <algorithm>
#include <utility>

namespace dg::audio {

namespace {

void setError(std::string* error, const std::string& message) {
  if (error != nullptr) {
    *error = message;
  }
}

} // namespace

WavFileBackend::WavFileBackend(WavFileBackendConfig config) : config_(std::move(config)) {}

WavFileBackend::~WavFileBackend() {
  close();
}

AudioBackendInfo WavFileBackend::info() const {
  AudioBackendInfo result;
  result.name = "wav-file";
  result.kind = BackendKind::OfflineFile;
  result.spec = config_.spec;
  result.preferredBlockFrames = config_.blockFrames;
  result.outputFormat = config_.format;
  result.realtime = false;
  return result;
}

bool WavFileBackend::open(const AudioSpec& spec, AudioRenderCallback callback, void* user,
                          std::string* error) {
  if (status_.open) {
    setError(error, "WAV backend is already open");
    return false;
  }
  if (callback == nullptr) {
    setError(error, "WAV backend requires a render callback");
    return false;
  }
  if (config_.blockFrames == 0) {
    setError(error, "WAV backend blockFrames must be > 0");
    return false;
  }
  if (spec.channels != kMixChannels) {
    setError(error, "WAV backend requires stereo output (2 channels)");
    return false;
  }
  if (spec.sampleRate < 8000 || spec.sampleRate > 192000) {
    setError(error, "WAV backend sample rate must be in [8000, 192000]");
    return false;
  }
  if (spec != config_.spec) {
    setError(error, "open() spec does not match WavFileBackendConfig::spec");
    return false;
  }
  if (config_.format != SampleFormat::Int16 && config_.format != SampleFormat::Float32) {
    setError(error, "WAV backend format must be Int16 or Float32");
    return false;
  }

  status_ = AudioBackendStatus{};
  if (!writer_.open(config_.path, spec.sampleRate, spec.channels, config_.format, error)) {
    status_.errors += 1;
    return false;
  }
  callback_ = callback;
  user_ = user;
  status_.open = true;
  return true;
}

bool WavFileBackend::start() {
  if (!status_.open || status_.running || !writer_.isOpen()) {
    return false;
  }
  status_.running = true;
  return true;
}

bool WavFileBackend::renderOffline(uint64_t frames, std::string* error) {
  setError(error, "");
  if (!status_.running) {
    setError(error, "WAV backend is not running; call open() and start() first");
    return false;
  }
  uint64_t rendered = 0;
  while (rendered < frames) {
    const uint64_t remaining = frames - rendered;
    const size_t chunk = static_cast<size_t>(
        std::min<uint64_t>(remaining, static_cast<uint64_t>(config_.blockFrames)));
    const size_t sampleCount = chunk * static_cast<size_t>(kMixChannels);
    floatBlock_.resize(sampleCount);
    callback_(user_, floatBlock_.data(), chunk);
    status_.callbacks += 1;

    bool wrote = false;
    if (config_.format == SampleFormat::Int16) {
      int16Block_.resize(sampleCount);
      convertFloatToPcm16(floatBlock_.data(), int16Block_.data(), sampleCount);
      wrote = writer_.writePcm16(int16Block_.data(), chunk, error);
    } else {
      wrote = writer_.writeFloat(floatBlock_.data(), chunk, error);
    }
    if (!wrote) {
      status_.errors += 1;
      return false;
    }
    status_.framesRendered += chunk;
    status_.framesOutput += chunk;
    rendered += chunk;
  }
  return true;
}

void WavFileBackend::stop() {
  if (!status_.open) {
    return;
  }
  if (writer_.isOpen()) {
    std::string ignored;
    if (!writer_.finish(&ignored)) {
      status_.errors += 1;
    }
  }
  status_.running = false;
}

void WavFileBackend::close() {
  if (!status_.open) {
    writer_.close();
    return;
  }
  if (status_.running || writer_.isOpen()) {
    stop();
  }
  writer_.close();
  callback_ = nullptr;
  user_ = nullptr;
  status_.open = false;
  status_.running = false;
  floatBlock_.clear();
  int16Block_.clear();
}

bool WavFileBackend::isRunning() const {
  return status_.running;
}

AudioBackendStatus WavFileBackend::status() const {
  return status_;
}

} // namespace dg::audio
