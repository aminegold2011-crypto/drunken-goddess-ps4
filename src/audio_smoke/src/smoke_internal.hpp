#pragma once

// Internal helpers shared by the smoke scenario, host and PS4 translation
// units (task p64). Not a public include.

#include "dg/audio/audio_clip.hpp"
#include "dg/audio/audio_stream.hpp"
#include "dg/audio/cue_controller.hpp"

#include <cstdint>
#include <cstdio>
#include <map>
#include <memory>
#include <string>

namespace dg::audio::smoke::internal {

inline std::string hex64(uint64_t value) {
  char buffer[32];
  std::snprintf(buffer, sizeof(buffer), "0x%016llx", static_cast<unsigned long long>(value));
  return std::string(buffer);
}

// Deterministic pass/fail check log. Every check prints one
// "audio_smoke: check name=<name> ok=<0|1>" marker; failures additionally print
// the detail string so CI logs explain the mismatch without hiding the count.
struct CheckLog {
  std::FILE* log = nullptr;
  int passed = 0;
  int failed = 0;
  std::string firstFailure;

  void check(const char* name, bool ok, const std::string& detail = std::string()) {
    if (ok) {
      ++passed;
    } else {
      ++failed;
      if (firstFailure.empty()) {
        firstFailure = name;
        if (!detail.empty()) {
          firstFailure += ": " + detail;
        }
      }
    }
    if (log != nullptr) {
      std::fprintf(log, "audio_smoke: check name=%s ok=%d\n", name, ok ? 1 : 0);
      if (!ok && !detail.empty()) {
        std::fprintf(log, "audio_smoke: check_fail name=%s detail=%s\n", name, detail.c_str());
      }
    }
  }
};

// Deterministic in-memory provider used by the host `--selftest` / metadata-only
// path when the real staged WAVs are absent (CI checkout without the original
// game cache). It uses the same five asset IDs, the same frame lengths and
// mono/stereo layouts as the real converted WAVs and mirrors WavAssetProvider's
// load/stream counters. It is never used on PS4 and never presented as a real
// asset run: the host prints assets=synthetic real_assets=absent and the check
// names carry the _synthetic suffix.
class SyntheticAssetProvider final : public CueAssetProvider {
 public:
  SyntheticAssetProvider() = default;

  std::shared_ptr<const AudioClip> loadClip(const std::string& assetId) override;
  std::shared_ptr<AudioStream> openStream(const std::string& assetId) override;

  const std::string& lastError() const noexcept { return lastError_; }
  size_t uniqueClipsLoaded() const noexcept { return clips_.size(); }
  uint64_t wavReads() const noexcept { return wavReads_; }
  uint64_t clipFailures() const noexcept { return clipFailures_; }
  uint64_t streamOpens() const noexcept { return streamOpens_; }
  uint64_t validatedFrames() const noexcept { return 0; }

 private:
  std::shared_ptr<const AudioClip> buildClip(const std::string& assetId);

  std::map<std::string, std::shared_ptr<const AudioClip>> clips_;
  std::string lastError_;
  uint64_t wavReads_ = 0;
  uint64_t clipFailures_ = 0;
  uint64_t streamOpens_ = 0;
};

}  // namespace dg::audio::smoke::internal
