#include "dg/audio/wav_io.hpp"

#include <algorithm>
#include <cstring>
#include <limits>

#if !defined(_WIN32)
#include <sys/types.h>
#endif

namespace dg::audio {

namespace {

void setError(std::string* error, const std::string& message) {
  if (error != nullptr) {
    *error = message;
  }
}

void clearError(std::string* error) {
  if (error != nullptr) {
    error->clear();
  }
}

#if defined(_WIN32)
int seekFile(std::FILE* file, int64_t offset, int origin) {
  return _fseeki64(file, offset, origin);
}
int64_t tellFile(std::FILE* file) {
  return _ftelli64(file);
}
#else
int seekFile(std::FILE* file, int64_t offset, int origin) {
  return fseeko(file, static_cast<off_t>(offset), origin);
}
int64_t tellFile(std::FILE* file) {
  return ftello(file);
}
#endif

uint16_t readU16(const uint8_t* data) noexcept {
  return static_cast<uint16_t>(static_cast<uint16_t>(data[0]) |
                               (static_cast<uint16_t>(data[1]) << 8));
}

uint32_t readU32(const uint8_t* data) noexcept {
  return static_cast<uint32_t>(data[0]) | (static_cast<uint32_t>(data[1]) << 8) |
         (static_cast<uint32_t>(data[2]) << 16) | (static_cast<uint32_t>(data[3]) << 24);
}

} // namespace

WavStreamWriter::~WavStreamWriter() {
  close();
}

bool WavStreamWriter::writeRaw(const void* data, size_t size, std::string* error) {
  if (file_ == nullptr) {
    setError(error, "WAV writer is not open");
    return false;
  }
  if (size == 0) {
    return true;
  }
  if (data == nullptr) {
    setError(error, "WAV writer received null data");
    return false;
  }
  const size_t written = std::fwrite(data, 1, size, file_);
  if (written != size) {
    setError(error, "failed to write WAV data to '" + path_ + "'");
    return false;
  }
  position_ += static_cast<uint64_t>(size);
  return true;
}

bool WavStreamWriter::writeU16(uint16_t value, std::string* error) {
  const uint8_t bytes[2] = {static_cast<uint8_t>(value & 0xFFu),
                            static_cast<uint8_t>((value >> 8) & 0xFFu)};
  return writeRaw(bytes, sizeof(bytes), error);
}

bool WavStreamWriter::writeU32(uint32_t value, std::string* error) {
  const uint8_t bytes[4] = {static_cast<uint8_t>(value & 0xFFu),
                            static_cast<uint8_t>((value >> 8) & 0xFFu),
                            static_cast<uint8_t>((value >> 16) & 0xFFu),
                            static_cast<uint8_t>((value >> 24) & 0xFFu)};
  return writeRaw(bytes, sizeof(bytes), error);
}

bool WavStreamWriter::patchU32(uint64_t offset, uint32_t value, std::string* error) {
  if (file_ == nullptr) {
    setError(error, "WAV writer is not open");
    return false;
  }
  if (seekFile(file_, static_cast<int64_t>(offset), SEEK_SET) != 0) {
    setError(error, "failed to seek in WAV file '" + path_ + "'");
    return false;
  }
  const uint8_t bytes[4] = {static_cast<uint8_t>(value & 0xFFu),
                            static_cast<uint8_t>((value >> 8) & 0xFFu),
                            static_cast<uint8_t>((value >> 16) & 0xFFu),
                            static_cast<uint8_t>((value >> 24) & 0xFFu)};
  const uint64_t savedPosition = position_;
  const bool ok = writeRaw(bytes, sizeof(bytes), error);
  position_ = savedPosition;
  return ok;
}

bool WavStreamWriter::open(const std::string& path, uint32_t sampleRate, uint16_t channels,
                           SampleFormat format, std::string* error) {
  clearError(error);
  if (file_ != nullptr) {
    setError(error, "WAV writer already has an open file");
    return false;
  }
  if (path.empty()) {
    setError(error, "WAV path is empty");
    return false;
  }
  if (sampleRate == 0) {
    setError(error, "WAV sample rate must be > 0");
    return false;
  }
  if (channels != 1 && channels != 2) {
    setError(error, "WAV writer supports mono or stereo (1 or 2 channels)");
    return false;
  }
  if (format != SampleFormat::Int16 && format != SampleFormat::Float32) {
    setError(error, "unsupported WAV sample format");
    return false;
  }

  file_ = std::fopen(path.c_str(), "wb");
  if (file_ == nullptr) {
    setError(error, "failed to create WAV file '" + path + "'");
    return false;
  }
  path_ = path;
  sampleRate_ = sampleRate;
  channels_ = channels;
  format_ = format;
  framesWritten_ = 0;
  position_ = 0;
  finished_ = false;
  hasFactChunk_ = (format_ == SampleFormat::Float32);

  const uint16_t bitsPerSample = format_ == SampleFormat::Float32 ? 32 : 16;
  const uint16_t blockAlign = static_cast<uint16_t>(channels * (bitsPerSample / 8));
  const uint32_t byteRate = sampleRate * static_cast<uint32_t>(blockAlign);
  const uint16_t formatTag = format_ == SampleFormat::Float32 ? 3 : 1;
  const uint16_t fmtChunkSize = format_ == SampleFormat::Float32 ? 18 : 16;

  bool ok = true;
  ok = ok && writeRaw("RIFF", 4, error);
  if (ok) {
    riffSizeOffset_ = position_;
    ok = writeU32(0, error); // patched on finish
  }
  ok = ok && writeRaw("WAVE", 4, error);
  ok = ok && writeRaw("fmt ", 4, error);
  ok = ok && writeU32(fmtChunkSize, error);
  ok = ok && writeU16(formatTag, error);
  ok = ok && writeU16(channels, error);
  ok = ok && writeU32(sampleRate, error);
  ok = ok && writeU32(byteRate, error);
  ok = ok && writeU16(blockAlign, error);
  ok = ok && writeU16(bitsPerSample, error);
  if (format_ == SampleFormat::Float32) {
    ok = ok && writeU16(0, error); // cbSize = 0
    ok = ok && writeRaw("fact", 4, error);
    ok = ok && writeU32(4, error);
    factFramesOffset_ = position_;
    ok = ok && writeU32(0, error); // patched on finish
  }
  ok = ok && writeRaw("data", 4, error);
  if (ok) {
    dataSizeOffset_ = position_;
    ok = writeU32(0, error); // patched on finish
  }

  if (!ok) {
    std::fclose(file_);
    file_ = nullptr;
    std::remove(path.c_str());
    path_.clear();
    return false;
  }
  return true;
}

bool WavStreamWriter::writeFloat(const float* interleaved, uint64_t frames, std::string* error) {
  clearError(error);
  if (!isOpen() || finished_) {
    setError(error, "WAV writer is not open for writing");
    return false;
  }
  if (frames == 0) {
    return true;
  }
  if (interleaved == nullptr) {
    setError(error, "WAV writer received null sample pointer");
    return false;
  }
  if (format_ == SampleFormat::Float32) {
    const uint64_t sampleCount = frames * static_cast<uint64_t>(channels_);
    if (sampleCount > (std::numeric_limits<size_t>::max() / sizeof(float))) {
      setError(error, "WAV frame count too large");
      return false;
    }
    if (!writeRaw(interleaved, static_cast<size_t>(sampleCount) * sizeof(float), error)) {
      return false;
    }
    framesWritten_ += frames;
    return true;
  }

  const uint64_t sampleCount = frames * static_cast<uint64_t>(channels_);
  if (sampleCount > static_cast<uint64_t>(std::numeric_limits<size_t>::max())) {
    setError(error, "WAV frame count too large");
    return false;
  }
  pcmScratch_.resize(static_cast<size_t>(sampleCount));
  convertFloatToPcm16(interleaved, pcmScratch_.data(), pcmScratch_.size());
  if (!writeRaw(pcmScratch_.data(), pcmScratch_.size() * sizeof(int16_t), error)) {
    return false;
  }
  framesWritten_ += frames;
  return true;
}

bool WavStreamWriter::writePcm16(const int16_t* interleaved, uint64_t frames, std::string* error) {
  clearError(error);
  if (!isOpen() || finished_) {
    setError(error, "WAV writer is not open for writing");
    return false;
  }
  if (format_ != SampleFormat::Int16) {
    setError(error, "writePcm16 requires an Int16 WAV writer");
    return false;
  }
  if (frames == 0) {
    return true;
  }
  if (interleaved == nullptr) {
    setError(error, "WAV writer received null sample pointer");
    return false;
  }
  const uint64_t sampleCount = frames * static_cast<uint64_t>(channels_);
  if (sampleCount > (std::numeric_limits<size_t>::max() / sizeof(int16_t))) {
    setError(error, "WAV frame count too large");
    return false;
  }
  if (!writeRaw(interleaved, static_cast<size_t>(sampleCount) * sizeof(int16_t), error)) {
    return false;
  }
  framesWritten_ += frames;
  return true;
}

bool WavStreamWriter::finish(std::string* error) {
  clearError(error);
  if (finished_ && file_ == nullptr) {
    return true;
  }
  if (file_ == nullptr) {
    setError(error, "WAV writer is not open");
    return false;
  }

  const uint64_t bytesPerSample = format_ == SampleFormat::Float32 ? 4 : 2;
  const uint64_t dataBytes = framesWritten_ * static_cast<uint64_t>(channels_) * bytesPerSample;
  bool ok = true;
  if ((dataBytes & 1u) != 0u) {
    const uint8_t pad = 0;
    ok = writeRaw(&pad, 1, error);
  }
  if (ok) {
    const uint64_t fileSize = position_;
    if (fileSize > 0xFFFFFFFFull) {
      setError(error, "WAV file exceeds 4 GiB RIFF limit");
      ok = false;
    } else {
      const uint32_t riffSize = static_cast<uint32_t>(fileSize - 8u);
      ok = patchU32(riffSizeOffset_, riffSize, error);
      if (ok) {
        ok = patchU32(dataSizeOffset_, static_cast<uint32_t>(dataBytes), error);
      }
      if (ok && hasFactChunk_) {
        ok = patchU32(factFramesOffset_, static_cast<uint32_t>(framesWritten_), error);
      }
    }
  }
  if (ok) {
    ok = (std::fflush(file_) == 0);
    if (!ok) {
      setError(error, "failed to flush WAV file '" + path_ + "'");
    }
  }
  if (std::fclose(file_) != 0 && ok) {
    setError(error, "failed to close WAV file '" + path_ + "'");
    ok = false;
  }
  file_ = nullptr;
  finished_ = ok;
  return ok;
}

void WavStreamWriter::close() noexcept {
  if (file_ != nullptr) {
    std::string ignored;
    finish(&ignored);
  }
}

bool writeWavPcm16FromFloat(const std::string& path, const float* interleaved, uint64_t frames,
                            uint32_t sampleRate, uint16_t channels, std::string* error) {
  WavStreamWriter writer;
  if (!writer.open(path, sampleRate, channels, SampleFormat::Int16, error)) {
    return false;
  }
  if (frames > 0 && !writer.writeFloat(interleaved, frames, error)) {
    writer.close();
    return false;
  }
  return writer.finish(error);
}

bool writeWavFloat32(const std::string& path, const float* interleaved, uint64_t frames,
                     uint32_t sampleRate, uint16_t channels, std::string* error) {
  WavStreamWriter writer;
  if (!writer.open(path, sampleRate, channels, SampleFormat::Float32, error)) {
    return false;
  }
  if (frames > 0 && !writer.writeFloat(interleaved, frames, error)) {
    writer.close();
    return false;
  }
  return writer.finish(error);
}

bool readWavFile(const std::string& path, WavData& out, std::string* error) {
  clearError(error);
  if (path.empty()) {
    setError(error, "WAV path is empty");
    return false;
  }
  std::FILE* file = std::fopen(path.c_str(), "rb");
  if (file == nullptr) {
    setError(error, "failed to open WAV file '" + path + "'");
    return false;
  }
  if (seekFile(file, 0, SEEK_END) != 0) {
    std::fclose(file);
    setError(error, "failed to seek WAV file '" + path + "'");
    return false;
  }
  const int64_t fileSizeSigned = tellFile(file);
  if (fileSizeSigned < 0 || seekFile(file, 0, SEEK_SET) != 0) {
    std::fclose(file);
    setError(error, "failed to size WAV file '" + path + "'");
    return false;
  }
  const uint64_t fileSize = static_cast<uint64_t>(fileSizeSigned);
  if (fileSize < 12) {
    std::fclose(file);
    setError(error, "WAV file is too small: '" + path + "'");
    return false;
  }
  if (fileSize > (1ull << 31)) {
    std::fclose(file);
    setError(error, "WAV file is too large to parse: '" + path + "'");
    return false;
  }
  std::vector<uint8_t> bytes(static_cast<size_t>(fileSize));
  const size_t read = std::fread(bytes.data(), 1, bytes.size(), file);
  std::fclose(file);
  if (read != bytes.size()) {
    setError(error, "failed to read WAV file '" + path + "'");
    return false;
  }

  if (std::memcmp(bytes.data(), "RIFF", 4) != 0 || std::memcmp(bytes.data() + 8, "WAVE", 4) != 0) {
    setError(error, "not a RIFF/WAVE file: '" + path + "'");
    return false;
  }
  const uint32_t riffSize = readU32(bytes.data() + 4);
  if (riffSize < 4 || static_cast<uint64_t>(riffSize) + 8u > fileSize) {
    setError(error, "invalid RIFF size in '" + path + "'");
    return false;
  }

  bool haveFormat = false;
  uint16_t formatTag = 0;
  uint16_t channels = 0;
  uint32_t sampleRate = 0;
  uint16_t blockAlign = 0;
  uint16_t bitsPerSample = 0;
  uint64_t dataOffset = 0;
  uint64_t dataSize = 0;
  bool haveData = false;

  uint64_t offset = 12;
  const uint64_t limit = static_cast<uint64_t>(riffSize) + 8u;
  while (offset + 8u <= limit) {
    const uint8_t* header = bytes.data() + offset;
    const uint32_t chunkSize = readU32(header + 4);
    const uint64_t bodyOffset = offset + 8u;
    if (bodyOffset + chunkSize > limit) {
      setError(error, "truncated WAV chunk in '" + path + "'");
      return false;
    }
    if (std::memcmp(header, "fmt ", 4) == 0) {
      if (chunkSize < 16) {
        setError(error, "short fmt chunk in '" + path + "'");
        return false;
      }
      const uint8_t* fmt = bytes.data() + bodyOffset;
      formatTag = readU16(fmt);
      channels = readU16(fmt + 2);
      sampleRate = readU32(fmt + 4);
      blockAlign = readU16(fmt + 12);
      bitsPerSample = readU16(fmt + 14);
      if (formatTag == 0xFFFEu) { // WAVE_FORMAT_EXTENSIBLE: subformat GUID starts at byte 24
        if (chunkSize < 40) {
          setError(error, "short extensible fmt chunk in '" + path + "'");
          return false;
        }
        formatTag = readU16(fmt + 24);
      }
      haveFormat = true;
    } else if (std::memcmp(header, "data", 4) == 0) {
      dataOffset = bodyOffset;
      dataSize = chunkSize;
      haveData = true;
    }
    offset = bodyOffset + chunkSize + (chunkSize & 1u);
  }

  if (!haveFormat) {
    setError(error, "missing fmt chunk in '" + path + "'");
    return false;
  }
  if (!haveData) {
    setError(error, "missing data chunk in '" + path + "'");
    return false;
  }
  if (channels != 1 && channels != 2) {
    setError(error, "unsupported WAV channel count (only mono/stereo supported)");
    return false;
  }
  if (sampleRate == 0) {
    setError(error, "invalid WAV sample rate");
    return false;
  }

  SampleFormat sourceFormat = SampleFormat::Int16;
  if (formatTag == 1u && bitsPerSample == 16u) {
    sourceFormat = SampleFormat::Int16;
  } else if (formatTag == 3u && bitsPerSample == 32u) {
    sourceFormat = SampleFormat::Float32;
  } else {
    setError(error, "unsupported WAV format (supported: PCM16 and IEEE float32)");
    return false;
  }

  const uint16_t bytesPerSample = bitsPerSample / 8;
  const uint16_t expectedBlockAlign = static_cast<uint16_t>(channels * bytesPerSample);
  if (blockAlign != expectedBlockAlign) {
    setError(error, "inconsistent WAV block alignment in '" + path + "'");
    return false;
  }
  if (dataSize % blockAlign != 0) {
    setError(error, "WAV data chunk is not a whole number of frames in '" + path + "'");
    return false;
  }

  const uint64_t frameCount = dataSize / blockAlign;
  const uint64_t sampleCount = frameCount * channels;
  WavData result;
  result.sampleRate = sampleRate;
  result.channels = channels;
  result.sourceFormat = sourceFormat;
  result.frameCount = frameCount;
  result.samples.resize(static_cast<size_t>(sampleCount));

  const uint8_t* data = bytes.data() + dataOffset;
  if (sourceFormat == SampleFormat::Int16) {
    for (uint64_t i = 0; i < sampleCount; ++i) {
      const uint16_t raw = readU16(data + i * 2u);
      const int16_t value = static_cast<int16_t>(raw);
      result.samples[static_cast<size_t>(i)] = pcm16ToFloat(value);
    }
  } else {
    for (uint64_t i = 0; i < sampleCount; ++i) {
      const uint32_t raw = readU32(data + i * 4u);
      float value = 0.0f;
      static_assert(sizeof(float) == sizeof(uint32_t), "IEEE float must be 32-bit");
      std::memcpy(&value, &raw, sizeof(float));
      result.samples[static_cast<size_t>(i)] = value;
    }
  }
  out = std::move(result);
  return true;
}

} // namespace dg::audio
