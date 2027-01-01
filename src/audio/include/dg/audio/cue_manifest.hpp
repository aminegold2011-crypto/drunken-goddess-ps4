#pragma once

#include <cstdint>
#include <map>
#include <memory>
#include <string>
#include <string_view>
#include <vector>

namespace dg::audio {

// Compact audio cue manifest (task g05) derived from b12's audio_cues.json.
// It maps SC_* SoundCues (SoundClass control assets are exposed separately) and
// CS_* EventScript packages to playable wave asset IDs and categories.
//
// Asset IDs have the form "<category>/<name>":
//   bgm/bgm010, se/PutGlass, me/me001, voice/EVE_000_000
// Mixer bus mapping follows c10/d06:
//   bgm -> BGM, se/me -> SFX (game SoundClass SC_SE), voice -> Voice.

struct CueAssetInfo {
  std::string id;          // "bgm/bgm010"
  std::string name;        // "bgm010"
  std::string category;    // "bgm", "se", "me", "voice"
  std::string family;      // b12 family, e.g. "EVE", "gameplay_se", "bgm020"
  std::string priority;    // b12 extraction priority: "P0".."P3"
  int priorityScore = 0;   // P0=3, P1=2, P2=1, P3=0 (runtime one-shot priority)
  std::string confidence;  // "high", "medium", "none"
  bool defaultLoop = false; // bgm tracks and *_Loop SE
  std::string bus;         // mixer bus name: "BGM", "SFX", "Voice"
};

struct CueRefSet {
  std::vector<std::string> bgm;
  std::vector<std::string> se;
  std::vector<std::string> me;
  std::vector<std::string> voice;
  std::vector<std::string> cues; // nested SC_* SoundCue references

  bool hasAnyAsset() const noexcept {
    return !bgm.empty() || !se.empty() || !me.empty() || !voice.empty();
  }
};

struct CueDefinition {
  std::string name;      // "SC_bgm010_Once" or "CS_EVENT_000_00"
  std::string source;    // "SC" (SoundCue) or "CS" (EventScript cue)
  std::string kind;      // "sound_cue" or "event_script"
  std::string category;  // SC: bgm/se...; CS: single category or "mixed"
  std::string bus;       // SC: "BGM"/"SFX"; CS: empty
  std::string mode;      // SC: "once", "variants", "single"
  std::string package;   // CS package directory, e.g. "EventScript/Event/EVENT_000"

  // SC SoundCue fields
  std::vector<std::string> variants;     // asset IDs in switch/variant order
  std::vector<std::string> nodes;        // decoded SoundCue node tokens
  std::vector<std::string> switchParams; // decoded switch parameter names
  std::vector<std::string> csRefs;       // CS scripts referencing this SoundCue

  // CS EventScript fields
  CueRefSet refs;

  bool isSoundCue() const noexcept { return source == "SC"; }
  bool isEventScript() const noexcept { return source == "CS"; }
};

struct DuckRuleConfig {
  std::string id;
  std::string trigger; // "voice_active" is the only automatic trigger
  std::string target;  // "BGM"
  float gain = 1.0f;
  float attackMs = 0.0f;
  float releaseMs = 0.0f;
  int priority = 0;
};

struct MixConfig {
  uint32_t sampleRate = 48000;
  uint16_t channels = 2;
  std::map<std::string, float> busGains;
  std::vector<std::string> bgmSlots;
  float bgmFadeInMs = 100.0f;
  float bgmCrossfadeMs = 400.0f;
  uint32_t fadeQuantumFrames = 64;
  uint32_t sePoolSize = 16;
  uint32_t sePoolMaxSize = 24;
  uint32_t sePoolMaxPerCue = 4;
  uint32_t voiceSlots = 2;
  std::vector<DuckRuleConfig> ducking;
};

struct CueManifestSummary {
  uint64_t b12Assets = 0;
  uint64_t waves = 0;
  uint64_t soundCues = 0;
  uint64_t controls = 0;
  uint64_t scCues = 0;
  uint64_t csCues = 0;
  uint64_t totalCues = 0;
  uint64_t mappedAssets = 0;
  uint64_t unmappedWaves = 0;
  uint64_t unreferencedAssets = 0;
  uint64_t unresolvedSoundClass = 0;
  uint64_t pendingConversion = 0;
  std::map<std::string, uint64_t> wavesByCategory;
  std::map<std::string, uint64_t> csCuesByCategory;
  std::map<std::string, uint64_t> csEffectiveByCategory;
  std::string sourceSha256;
  bool sourceShaMatch = false;
};

class CueManifest {
public:
  static constexpr const char* kSchema = "dgps4.audio_cue_manifest/v1";

  // Parse a manifest file or JSON text. Returns false and fills *error (when
  // non-null) on I/O, syntax, schema or referential-integrity failures.
  bool loadFromFile(const std::string& path, std::string* error = nullptr);
  bool loadFromJson(std::string_view json, std::string* error = nullptr);

  // Lookups (returned asset pointers stay valid while the manifest is alive).
  const CueAssetInfo* findAsset(std::string_view id) const noexcept;
  std::vector<const CueAssetInfo*> findAssetsByName(std::string_view name) const;
  const CueDefinition* findCue(std::string_view name) const noexcept;
  std::vector<const CueAssetInfo*> assetsByCategory(std::string_view category) const;

  // Expands a cue name to playable wave asset IDs (deduplicated, stable order).
  //   SC_* SoundCue: its variants (switch order), including direct assets.
  //   CS_* EventScript: direct refs (bgm, se, me, voice) followed by the
  //   variants of every nested SC SoundCue referenced by the script.
  // Returns an empty vector for unknown cue names.
  std::vector<std::string> resolveCueAssets(std::string_view cueName) const;

  const std::map<std::string, CueAssetInfo>& assets() const noexcept { return assets_; }
  const std::map<std::string, CueDefinition>& cues() const noexcept { return cues_; }
  const std::map<std::string, std::vector<std::string>>& nameCollisions() const noexcept {
    return nameCollisions_;
  }
  const std::map<std::string, std::vector<std::string>>& bgmFamilies() const noexcept {
    return bgmFamilies_;
  }
  const std::map<std::string, std::vector<std::string>>& seNumberedGroups() const noexcept {
    return seNumberedGroups_;
  }
  // SoundClass short name ("SC_BGM") -> mixer bus name ("BGM").
  const std::map<std::string, std::string>& soundClassBuses() const noexcept {
    return soundClassBuses_;
  }
  // Non-wave control assets: id -> kind ("sound_class", "sound_mix", ...).
  const std::map<std::string, std::string>& controls() const noexcept { return controls_; }
  const std::vector<std::string>& unreferencedAssets() const noexcept {
    return unreferencedAssets_;
  }
  const std::vector<std::string>& unresolvedSoundClass() const noexcept {
    return unresolvedSoundClass_;
  }
  const std::vector<std::string>& unmappedWaves() const noexcept { return unmappedWaves_; }
  const MixConfig& mix() const noexcept { return mix_; }
  const CueManifestSummary& summary() const noexcept { return summary_; }

private:
  std::map<std::string, CueAssetInfo> assets_;
  // Bare asset name -> list of category-qualified IDs (collision-safe; IDs
  // keep CueManifest safely copyable/movable without dangling pointers).
  std::map<std::string, std::vector<std::string>> assetsByName_;
  std::map<std::string, CueDefinition> cues_;
  std::map<std::string, std::vector<std::string>> nameCollisions_;
  std::map<std::string, std::vector<std::string>> bgmFamilies_;
  std::map<std::string, std::vector<std::string>> seNumberedGroups_;
  std::map<std::string, std::string> soundClassBuses_;
  std::map<std::string, std::string> controls_;
  std::vector<std::string> unreferencedAssets_;
  std::vector<std::string> unresolvedSoundClass_;
  std::vector<std::string> unmappedWaves_;
  MixConfig mix_;
  CueManifestSummary summary_;
};

} // namespace dg::audio
