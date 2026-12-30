#pragma once

// Real converted-WAV cue asset provider for the PS4 AudioOut smoke (task p64).
//
// The smoke binary never parses the big extracted audio manifest at runtime.
// Instead tools/audio/prepare_audio_smoke_assets.py verifies the selected real
// decoded WAVs against data/audio/audio_smoke_assets.json and stages:
//   <assets-dir>/audio_smoke_assets.tsv   (asset_id, wav_path, frames,
//                                          sample_rate, channels, bytes, sha256)
//   <assets-dir>/wav/<wav_path>           (byte-identical copies of the real
//                                          decoded game WAVs; never committed)
//
// WavAssetProvider maps a cue manifest asset ID to its staged WAV, loads it
// through dg::audio::readWavFile(), validates sample rate / channels / frame
// count / byte size against the TSV row and hands the clip (one-shots) or a
// seekable MemoryAudioStream (BGM) to CueController. Any mismatch or missing
// file fails loudly via lastError() and a nullptr return so the controller
// reports CueStatus::AssetUnavailable instead of silently rendering silence.

#include "dg/audio/audio_clip.hpp"
#include "dg/audio/audio_stream.hpp"
#include "dg/audio/cue_controller.hpp"

#include <cstdint>
#include <map>
#include <memory>
#include <string>
#include <vector>

namespace dg::audio::smoke {

struct SmokeAssetRecord {
  std::string assetId;
  std::string wavPath;  // relative to the wav root (e.g. "BGM/bgm150_2.wav")
  uint64_t frames = 0;
  uint32_t sampleRate = 0;
  uint16_t channels = 0;
  uint64_t bytes = 0;
  std::string sha256;
};

class SmokeAssetTable {
public:
  // Parses the staged TSV. Skips blank and '#' comment lines; requires the
  // exact column header written by prepare_audio_smoke_assets.py.
  bool loadFromTsv(const std::string& path, std::string* error = nullptr);

  const SmokeAssetRecord* find(const std::string& assetId) const noexcept;
  const std::vector<SmokeAssetRecord>& records() const noexcept { return records_; }
  size_t size() const noexcept { return records_.size(); }

private:
  std::vector<SmokeAssetRecord> records_;
  std::map<std::string, size_t> index_;
};

class WavAssetProvider final : public CueAssetProvider {
public:
  WavAssetProvider(const SmokeAssetTable& table, std::string wavRoot);

  std::shared_ptr<const AudioClip> loadClip(const std::string& assetId) override;
  std::shared_ptr<AudioStream> openStream(const std::string& assetId) override;

  // Last failure from loadClip/openStream (empty until a failure occurs).
  const std::string& lastError() const noexcept { return lastError_; }
  const std::string& wavRoot() const noexcept { return wavRoot_; }
  size_t uniqueClipsLoaded() const noexcept { return clips_.size(); }
  uint64_t wavReads() const noexcept { return wavReads_; }
  uint64_t clipFailures() const noexcept { return clipFailures_; }
  uint64_t streamOpens() const noexcept { return streamOpens_; }
  uint64_t validatedFrames() const noexcept { return validatedFrames_; }
  bool hasClip(const std::string& assetId) const noexcept {
    return clips_.find(assetId) != clips_.end();
  }

private:
  const SmokeAssetTable& table_;
  std::string wavRoot_;
  std::map<std::string, std::shared_ptr<const AudioClip>> clips_;
  std::string lastError_;
  uint64_t wavReads_ = 0;
  uint64_t clipFailures_ = 0;
  uint64_t streamOpens_ = 0;
  uint64_t validatedFrames_ = 0;
};

// Joins a directory and a relative path using '/', avoiding a double slash.
std::string joinAssetPath(const std::string& root, const std::string& relative);

}  // namespace dg::audio::smoke
