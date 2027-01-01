#pragma once

#include "dg/audio/audio_types.hpp"

#include <cstdint>
#include <cstdio>
#include <string>
#include <vector>

namespace dg::audio {

// Decoded WAV file: normalized interleaved float samples plus source metadata.
struct WavData {
  uint32_t sampleRate = 0;
  uint16_t channels = 0;
  SampleFormat sourceFormat = SampleFormat::Int16;
  uint64_t frameCount = 0;
  std::vector<float> samples; // interleaved, normalized float (same convention as AudioClip)
};

// Streaming WAV writer for dependency-free host output.
// Supported layouts:
//   SampleFormat::Int16   16-bit PCM, fmt chunk 16 bytes, no fact chunk (44-byte header)
//   SampleFormat::Float32 32-bit IEEE float, 18-byte fmt chunk (cbSize=0) + fact chunk
//                         (58-byte header)
// The header is written on open() with placeholder sizes and patched on finish().
// finish()/close() finalize the file and are idempotent.
class WavStreamWriter {
public:
  WavStreamWriter() = default;
  ~WavStreamWriter();

  WavStreamWriter(const WavStreamWriter&) = delete;
  WavStreamWriter& operator=(const WavStreamWriter&) = delete;
  WavStreamWriter(WavStreamWriter&&) = delete;
  WavStreamWriter& operator=(WavStreamWriter&&) = delete;

  // sampleRate > 0, channels in {1, 2}. Creates/truncates the file.
  bool open(const std::string& path, uint32_t sampleRate, uint16_t channels,
            SampleFormat format, std::string* error = nullptr);

  // Writes interleaved frames in the writer's configured format. For Int16 writers,
  // writeFloat() converts via convertFloatToPcm16(); for Float32 writers, writePcm16()
  // is rejected (use writeFloat()).
  bool writeFloat(const float* interleaved, uint64_t frames, std::string* error = nullptr);
  bool writePcm16(const int16_t* interleaved, uint64_t frames, std::string* error = nullptr);

  // Patches RIFF/data/fact sizes, pads an odd data chunk, flushes and closes the file.
  bool finish(std::string* error = nullptr);
  void close() noexcept;

  bool isOpen() const noexcept { return file_ != nullptr; }
  bool isFinished() const noexcept { return finished_; }
  uint64_t framesWritten() const noexcept { return framesWritten_; }
  SampleFormat format() const noexcept { return format_; }
  uint32_t sampleRate() const noexcept { return sampleRate_; }
  uint16_t channels() const noexcept { return channels_; }
  const std::string& path() const noexcept { return path_; }

private:
  bool writeRaw(const void* data, size_t size, std::string* error);
  bool writeU16(uint16_t value, std::string* error);
  bool writeU32(uint32_t value, std::string* error);
  bool patchU32(uint64_t offset, uint32_t value, std::string* error);

  std::FILE* file_ = nullptr;
  std::string path_;
  uint32_t sampleRate_ = 0;
  uint16_t channels_ = 0;
  SampleFormat format_ = SampleFormat::Int16;
  uint64_t framesWritten_ = 0;
  uint64_t position_ = 0;
  uint64_t riffSizeOffset_ = 0;
  uint64_t dataSizeOffset_ = 0;
  uint64_t factFramesOffset_ = 0;
  bool hasFactChunk_ = false;
  bool finished_ = false;
  std::vector<int16_t> pcmScratch_;
};

// Convenience whole-buffer writers (built on WavStreamWriter).
bool writeWavPcm16FromFloat(const std::string& path, const float* interleaved, uint64_t frames,
                            uint32_t sampleRate, uint16_t channels,
                            std::string* error = nullptr);
bool writeWavFloat32(const std::string& path, const float* interleaved, uint64_t frames,
                     uint32_t sampleRate, uint16_t channels, std::string* error = nullptr);

// Reads a RIFF/WAVE file into normalized float samples. Supports:
//   - PCM 16-bit (format tag 1; also WAVE_FORMAT_EXTENSIBLE with subformat PCM)
//   - IEEE float 32-bit (format tag 3; also extensible subformat IEEE float)
//   - mono or stereo, any sample rate > 0
// Unknown chunks are skipped. Returns false and fills *error on malformed/unsupported input.
bool readWavFile(const std::string& path, WavData& out, std::string* error = nullptr);

} // namespace dg::audio
