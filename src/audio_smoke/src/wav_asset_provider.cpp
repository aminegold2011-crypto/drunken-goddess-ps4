#include "dg/audio_smoke/wav_asset_provider.hpp"

#include "dg/audio/wav_io.hpp"

#include <cerrno>
#include <cstdio>
#include <cstdlib>
#include <utility>

namespace dg::audio::smoke {

namespace {

std::string trimTrailingCr(std::string line) {
  if (!line.empty() && line.back() == '\r') {
    line.pop_back();
  }
  return line;
}

std::vector<std::string> splitTabs(const std::string& line) {
  std::vector<std::string> fields;
  std::string current;
  for (char ch : line) {
    if (ch == '\t') {
      fields.push_back(current);
      current.clear();
    } else {
      current.push_back(ch);
    }
  }
  fields.push_back(current);
  return fields;
}

bool parseU64(const std::string& text, uint64_t* out) {
  if (text.empty() || text[0] == '-' || text[0] == '+') return false;
  errno = 0;
  char* end = nullptr;
  const unsigned long long value = std::strtoull(text.c_str(), &end, 10);
  if (errno != 0 || end == text.c_str() || *end != '\0') return false;
  *out = static_cast<uint64_t>(value);
  return true;
}

bool fileSizeBytes(const std::string& path, uint64_t* outSize) {
  std::FILE* file = std::fopen(path.c_str(), "rb");
  if (file == nullptr) return false;
  if (std::fseek(file, 0, SEEK_END) != 0) {
    std::fclose(file);
    return false;
  }
  const long size = std::ftell(file);
  std::fclose(file);
  if (size < 0) return false;
  *outSize = static_cast<uint64_t>(size);
  return true;
}

void setError(std::string* error, const std::string& message) {
  if (error != nullptr) *error = message;
}

}  // namespace

std::string joinAssetPath(const std::string& root, const std::string& relative) {
  if (root.empty()) return relative;
  if (relative.empty()) return root;
  const bool rootSlash = root.back() == '/' || root.back() == '\\';
  const bool relSlash = relative.front() == '/' || relative.front() == '\\';
  if (rootSlash && relSlash) {
    return root + relative.substr(1);
  }
  if (!rootSlash && !relSlash) {
    return root + "/" + relative;
  }
  return root + relative;
}

bool SmokeAssetTable::loadFromTsv(const std::string& path, std::string* error) {
  records_.clear();
  index_.clear();
  std::FILE* file = std::fopen(path.c_str(), "rb");
  if (file == nullptr) {
    setError(error, "cannot open smoke asset TSV: " + path);
    return false;
  }
  std::string header;
  bool haveHeader = false;
  size_t lineNo = 0;
  char buffer[4096];
  while (std::fgets(buffer, static_cast<int>(sizeof(buffer)), file) != nullptr) {
    ++lineNo;
    std::string line = trimTrailingCr(std::string(buffer));
    while (!line.empty() && (line.back() == '\n' || line.back() == '\r')) line.pop_back();
    if (line.empty() || line[0] == '#') continue;
    if (!haveHeader) {
      header = line;
      haveHeader = true;
      if (header !=
          "asset_id\twav_path\tframes\tsample_rate\tchannels\tbytes\tsha256") {
        std::fclose(file);
        setError(error, "unexpected smoke asset TSV header in " + path + ": " + header);
        return false;
      }
      continue;
    }
    const std::vector<std::string> fields = splitTabs(line);
    if (fields.size() != 7) {
      std::fclose(file);
      setError(error, "smoke asset TSV line " + std::to_string(lineNo) + " has " +
                          std::to_string(fields.size()) + " columns (expected 7): " + path);
      return false;
    }
    SmokeAssetRecord record;
    record.assetId = fields[0];
    record.wavPath = fields[1];
    uint64_t frames = 0;
    uint64_t sampleRate = 0;
    uint64_t channels = 0;
    uint64_t bytes = 0;
    if (!parseU64(fields[2], &frames) || !parseU64(fields[3], &sampleRate) ||
        !parseU64(fields[4], &channels) || !parseU64(fields[5], &bytes) ||
        fields[6].size() != 64) {
      std::fclose(file);
      setError(error, "smoke asset TSV line " + std::to_string(lineNo) +
                          " has malformed numeric/sha256 fields: " + path);
      return false;
    }
    if (sampleRate == 0 || sampleRate > 0xFFFFFFFFull || channels == 0 || channels > 2) {
      std::fclose(file);
      setError(error, "smoke asset TSV line " + std::to_string(lineNo) +
                          " has unsupported rate/channels: " + path);
      return false;
    }
    if (record.assetId.empty() || record.wavPath.empty() ||
        index_.find(record.assetId) != index_.end()) {
      std::fclose(file);
      setError(error, "smoke asset TSV line " + std::to_string(lineNo) +
                          " has an empty or duplicate asset_id: " + path);
      return false;
    }
    record.frames = frames;
    record.sampleRate = static_cast<uint32_t>(sampleRate);
    record.channels = static_cast<uint16_t>(channels);
    record.bytes = bytes;
    record.sha256 = fields[6];
    index_[record.assetId] = records_.size();
    records_.push_back(std::move(record));
  }
  std::fclose(file);
  if (!haveHeader || records_.empty()) {
    setError(error, "smoke asset TSV has no records: " + path);
    return false;
  }
  return true;
}

const SmokeAssetRecord* SmokeAssetTable::find(const std::string& assetId) const noexcept {
  const auto it = index_.find(assetId);
  if (it == index_.end()) return nullptr;
  return &records_[it->second];
}

WavAssetProvider::WavAssetProvider(const SmokeAssetTable& table, std::string wavRoot)
    : table_(table), wavRoot_(std::move(wavRoot)) {}

std::shared_ptr<const AudioClip> WavAssetProvider::loadClip(const std::string& assetId) {
  const auto cached = clips_.find(assetId);
  if (cached != clips_.end()) {
    return cached->second;
  }
  const SmokeAssetRecord* record = table_.find(assetId);
  if (record == nullptr) {
    lastError_ = "asset not present in smoke asset table: " + assetId;
    ++clipFailures_;
    return nullptr;
  }
  const std::string wavPath = joinAssetPath(wavRoot_, record->wavPath);
  uint64_t actualBytes = 0;
  if (!fileSizeBytes(wavPath, &actualBytes)) {
    lastError_ = "missing staged WAV for " + assetId + ": " + wavPath;
    ++clipFailures_;
    return nullptr;
  }
  if (actualBytes != record->bytes) {
    lastError_ = "staged WAV size mismatch for " + assetId + ": " + wavPath + " has " +
                 std::to_string(actualBytes) + " bytes, table expects " +
                 std::to_string(record->bytes);
    ++clipFailures_;
    return nullptr;
  }
  WavData wav;
  std::string readError;
  if (!readWavFile(wavPath, wav, &readError)) {
    lastError_ = "cannot decode staged WAV for " + assetId + ": " + wavPath + ": " + readError;
    ++clipFailures_;
    return nullptr;
  }
  ++wavReads_;
  if (wav.sampleRate != record->sampleRate || wav.channels != record->channels ||
      wav.frameCount != record->frames) {
    lastError_ = "decoded WAV metadata mismatch for " + assetId + ": " + wavPath + " rate=" +
                 std::to_string(wav.sampleRate) + " channels=" + std::to_string(wav.channels) +
                 " frames=" + std::to_string(wav.frameCount) + ", table expects rate=" +
                 std::to_string(record->sampleRate) + " channels=" +
                 std::to_string(record->channels) + " frames=" + std::to_string(record->frames);
    ++clipFailures_;
    return nullptr;
  }
  std::shared_ptr<const AudioClip> clip;
  try {
    clip = std::make_shared<AudioClip>(std::move(wav.samples), wav.sampleRate, wav.channels);
  } catch (const std::exception& exc) {
    lastError_ = "cannot build AudioClip for " + assetId + ": " + exc.what();
    ++clipFailures_;
    return nullptr;
  }
  validatedFrames_ += record->frames;
  clips_[assetId] = clip;
  return clip;
}

std::shared_ptr<AudioStream> WavAssetProvider::openStream(const std::string& assetId) {
  std::shared_ptr<const AudioClip> clip = loadClip(assetId);
  if (!clip) {
    return nullptr;
  }
  ++streamOpens_;
  return std::make_shared<MemoryAudioStream>(clip);
}

}  // namespace dg::audio::smoke
