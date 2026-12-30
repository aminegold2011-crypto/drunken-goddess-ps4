// Host tests for the g05 audio cue controller and compact cue manifest.
//
// All audio sources are synthetic in-memory PCM clips supplied through
// MemoryCueAssetProvider; no original game media or converted game audio is
// required. The committed manifest (data/audio/audio_cue_manifest.json) is
// loaded from DG_AUDIO_CUE_MANIFEST_PATH (defined by CMake) with relative
// fallbacks for manual runs.

#include "dg/audio/audio_backend.hpp"
#include "dg/audio/audio_clip.hpp"
#include "dg/audio/audio_stream.hpp"
#include "dg/audio/audio_types.hpp"
#include "dg/audio/cue_controller.hpp"
#include "dg/audio/cue_manifest.hpp"
#include "dg/audio/mixer.hpp"
#include "dg/audio/wav_backend.hpp"
#include "dg/audio/wav_io.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <iomanip>
#include <iostream>
#include <limits>
#include <map>
#include <memory>
#include <set>
#include <sstream>
#include <string>
#include <utility>
#include <vector>

using namespace dg::audio;

namespace {

constexpr double kPi = 3.14159265358979323846;
constexpr double kSqrtHalf = 0.70710678118654752440;
constexpr uint64_t kAnyPlaybackId = std::numeric_limits<uint64_t>::max();
constexpr float kDuckGain = 0.398f;
constexpr size_t kQuantumFrames = 64;

int gChecks = 0;
int gFailures = 0;
std::string gOutDir = "test_output";
std::string gManifestOverride;
CueManifest gManifest;
bool gManifestLoaded = false;

void failMessage(const char* file, int line, const std::string& message) {
  ++gFailures;
  std::cout << "    FAIL " << file << ":" << line << ": " << message << "\n";
}

void checkBool(bool condition, const char* expression, const char* file, int line) {
  ++gChecks;
  if (!condition) {
    failMessage(file, line, std::string("condition false: ") + expression);
  }
}

void checkInt(long long actual, long long expected, const char* expression, const char* file,
              int line) {
  ++gChecks;
  if (actual != expected) {
    failMessage(file, line, std::string(expression) + " (actual=" + std::to_string(actual) +
                                 ", expected=" + std::to_string(expected) + ")");
  }
}

void checkNear(double actual, double expected, double epsilon, const char* actualExpr,
               const char* expectedExpr, const char* file, int line) {
  ++gChecks;
  const double diff = std::fabs(actual - expected);
  if (!(diff <= epsilon)) {
    std::ostringstream message;
    message << actualExpr << " = " << std::setprecision(10) << actual << ", " << expectedExpr
            << " = " << expected << ", |diff| = " << diff << " > " << epsilon;
    failMessage(file, line, message.str());
  }
}

#define CHECK(condition) checkBool((condition), #condition, __FILE__, __LINE__)
#define CHECK_EQ_INT(actual, expected) \
  checkInt(static_cast<long long>(actual), static_cast<long long>(expected), \
           #actual " == " #expected, __FILE__, __LINE__)
#define CHECK_NEAR(actual, expected, epsilon) \
  checkNear(static_cast<double>(actual), static_cast<double>(expected), static_cast<double>(epsilon), \
            #actual, #expected, __FILE__, __LINE__)

// ---------------------------------------------------------------------------
// Helpers: synthetic clips, rendering, manifest path, events
// ---------------------------------------------------------------------------

std::string joinPath(const std::string& name) {
  return (std::filesystem::path(gOutDir) / name).string();
}

std::string findManifestPath() {
  if (!gManifestOverride.empty()) {
    return gManifestOverride;
  }
  std::vector<std::string> candidates;
#ifdef DG_AUDIO_CUE_MANIFEST_PATH
  candidates.emplace_back(DG_AUDIO_CUE_MANIFEST_PATH);
#endif
  candidates.push_back("data/audio/audio_cue_manifest.json");
  candidates.push_back("../data/audio/audio_cue_manifest.json");
  candidates.push_back("../../data/audio/audio_cue_manifest.json");
  candidates.push_back("../../../data/audio/audio_cue_manifest.json");
  candidates.push_back("../../../../data/audio/audio_cue_manifest.json");
  for (const std::string& candidate : candidates) {
    std::error_code ec;
    if (std::filesystem::exists(candidate, ec) && !ec) {
      return candidate;
    }
  }
  return std::string();
}

bool loadManifestFile(const std::string& path, CueManifest& out, std::string* error) {
  return out.loadFromFile(path, error);
}

std::shared_ptr<const AudioClip> makeStereoClip(size_t frames, float left, float right) {
  std::vector<float> samples(frames * 2);
  for (size_t i = 0; i < frames; ++i) {
    samples[i * 2] = left;
    samples[i * 2 + 1] = right;
  }
  return std::make_shared<const AudioClip>(std::move(samples), kMixSampleRate, kMixChannels);
}

std::shared_ptr<const AudioClip> makeMonoClip(size_t frames, float value) {
  return std::make_shared<const AudioClip>(std::vector<float>(frames, value), kMixSampleRate,
                                           static_cast<uint16_t>(1));
}

std::shared_ptr<const AudioClip> makeSineStereoClip(size_t frames, double frequency,
                                                    double amplitude) {
  std::vector<float> samples(frames * 2);
  for (size_t n = 0; n < frames; ++n) {
    const float value = static_cast<float>(
        amplitude * std::sin(2.0 * kPi * frequency * static_cast<double>(n) /
                             static_cast<double>(kMixSampleRate)));
    samples[n * 2] = value;
    samples[n * 2 + 1] = value;
  }
  return std::make_shared<const AudioClip>(std::move(samples), kMixSampleRate, kMixChannels);
}

void putConstClip(MemoryCueAssetProvider& provider, const std::string& assetId, size_t frames,
                  float value) {
  provider.putClip(assetId, makeStereoClip(frames, value, value));
}

void putConstStream(MemoryCueAssetProvider& provider, const std::string& assetId, size_t frames,
                    float value, size_t maxFramesPerRead = 0) {
  provider.putStreamClip(assetId, makeStereoClip(frames, value, value), maxFramesPerRead);
}

std::vector<float> render(CueController& controller, size_t frames) {
  std::vector<float> out(frames * 2, 0.0f);
  controller.renderFloat(out.data(), frames);
  return out;
}

std::vector<float> renderBlock(CueController& controller, size_t frames = kQuantumFrames) {
  return render(controller, frames);
}

void renderBlocks(CueController& controller, size_t blocks) {
  std::vector<float> out(blocks * kQuantumFrames * 2, 0.0f);
  controller.renderFloat(out.data(), blocks * kQuantumFrames);
}

float leftOf(const std::vector<float>& interleaved, size_t frame = 0) {
  return interleaved[frame * 2];
}

float rightOf(const std::vector<float>& interleaved, size_t frame = 0) {
  return interleaved[frame * 2 + 1];
}

bool allZero(const std::vector<float>& interleaved) {
  for (float sample : interleaved) {
    if (sample != 0.0f) {
      return false;
    }
  }
  return true;
}

bool initController(CueController& controller, CueAssetProvider* provider) {
  const bool ok = controller.init(gManifest, provider);
  CHECK(ok);
  CHECK(controller.isLoaded());
  return ok;
}

size_t countEvents(const std::vector<CueEvent>& events, CueEventType type) {
  size_t count = 0;
  for (const CueEvent& event : events) {
    if (event.type == type) {
      ++count;
    }
  }
  return count;
}

bool hasEvent(const std::vector<CueEvent>& events, CueEventType type,
              uint64_t playbackId = kAnyPlaybackId) {
  for (const CueEvent& event : events) {
    if (event.type == type && (playbackId == kAnyPlaybackId || event.playbackId == playbackId)) {
      return true;
    }
  }
  return false;
}

// Minimal valid manifest used to test behaviors not exercised by committed
// assets (e.g. an SE asset with the loop flag) and strict validation errors.
std::string minimalManifestJson() {
  return R"JSON({
  "schema": "dgps4.audio_cue_manifest/v1",
  "source": {"sha256": "synthetic", "sha256_match": true},
  "controls": {},
  "summary": {
    "b12_assets": 5, "waves": 4, "sound_cues": 2, "controls": 0,
    "sc_cues": 2, "cs_cues": 0, "total_cues": 2, "mapped_assets": 4,
    "unmapped_waves": 0, "unreferenced_assets": 0, "unresolved_sound_class": 0,
    "waves_by_category": {"bgm": 1, "se": 2, "me": 0, "voice": 1},
    "cs_cues_by_category": {},
    "cs_effective_by_category": {}
  },
  "mix": {
    "sample_rate": 48000, "channels": 2,
    "buses": {"Master": 1.0, "BGM": 1.0, "SFX": 1.0, "Voice": 1.0, "UI": 1.0},
    "bgm_slots": ["A", "B"],
    "bgm_fade_in_ms": 100.0, "bgm_crossfade_ms": 400.0, "fade_quantum_frames": 64,
    "se_pool_size": 4, "se_pool_max_size": 8, "se_pool_max_per_cue": 2, "voice_slots": 2,
    "ducking": [
      {"id": "voice_active", "trigger": "voice_active", "target": "BGM",
       "gain": 0.398, "attack_ms": 50.0, "release_ms": 250.0, "priority": 30}
    ]
  },
  "assets": {
    "bgm/LoopBgm": {"cat": "bgm", "fam": "LoopBgm", "prio": "P0", "conf": "high", "flags": ["loop"]},
    "se/LoopSe": {"cat": "se", "fam": "test_se", "prio": "P0", "conf": "high", "flags": ["loop"]},
    "se/Shot": {"cat": "se", "fam": "test_se", "prio": "P1", "conf": "high"},
    "voice/Line": {"cat": "voice", "fam": "test_voice", "prio": "P2", "conf": "medium"}
  },
  "cues": {
    "SC_LoopSe": {"src": "SC", "cat": "se", "bus": "SFX", "mode": "single",
      "variants": ["se/LoopSe"], "nodes": ["SoundNodeWavePlayer"], "switch": [], "cs_refs": []},
    "SC_Shot": {"src": "SC", "cat": "se", "bus": "SFX", "mode": "single",
      "variants": ["se/Shot"], "nodes": ["SoundNodeWavePlayer"], "switch": [], "cs_refs": []}
  }
})JSON";
}

// ---------------------------------------------------------------------------
// Tests: manifest loading, counts, categories, coverage, unresolved assets
// ---------------------------------------------------------------------------

void testManifestSummaryAndCoverage() {
  CHECK(gManifestLoaded);
  CHECK(std::string(CueManifest::kSchema) == "dgps4.audio_cue_manifest/v1");

  const CueManifestSummary& summary = gManifest.summary();
  CHECK_EQ_INT(summary.b12Assets, 906);
  CHECK_EQ_INT(summary.waves, 890);
  CHECK_EQ_INT(summary.soundCues, 5);
  CHECK_EQ_INT(summary.controls, 11);
  CHECK_EQ_INT(summary.scCues, 5);
  CHECK_EQ_INT(summary.csCues, 95);
  CHECK_EQ_INT(summary.totalCues, 100);
  CHECK_EQ_INT(summary.mappedAssets, 790);
  CHECK_EQ_INT(summary.unmappedWaves, 100);
  CHECK_EQ_INT(summary.unreferencedAssets, 14);
  CHECK_EQ_INT(summary.unresolvedSoundClass, 4);
  CHECK_EQ_INT(summary.pendingConversion, 890);
  CHECK(summary.sourceSha256 ==
        "33fe93edb902ff91a24e10769ab98b7c3647f544fbba6da206bdd681e9e226aa");
  CHECK(summary.sourceShaMatch);

  CHECK_EQ_INT(summary.wavesByCategory.size(), 4);
  CHECK_EQ_INT(summary.wavesByCategory.at("bgm"), 31);
  CHECK_EQ_INT(summary.wavesByCategory.at("me"), 6);
  CHECK_EQ_INT(summary.wavesByCategory.at("se"), 144);
  CHECK_EQ_INT(summary.wavesByCategory.at("voice"), 709);

  CHECK_EQ_INT(summary.csCuesByCategory.size(), 4);
  CHECK_EQ_INT(summary.csCuesByCategory.at("me"), 2);
  CHECK_EQ_INT(summary.csCuesByCategory.at("mixed"), 38);
  CHECK_EQ_INT(summary.csCuesByCategory.at("se"), 18);
  CHECK_EQ_INT(summary.csCuesByCategory.at("voice"), 37);

  CHECK_EQ_INT(summary.csEffectiveByCategory.size(), 4);
  CHECK_EQ_INT(summary.csEffectiveByCategory.at("bgm"), 12);
  CHECK_EQ_INT(summary.csEffectiveByCategory.at("me"), 6);
  CHECK_EQ_INT(summary.csEffectiveByCategory.at("se"), 78);
  CHECK_EQ_INT(summary.csEffectiveByCategory.at("voice"), 681);

  // Asset table and category counts.
  CHECK_EQ_INT(gManifest.assets().size(), 890);
  CHECK_EQ_INT(gManifest.cues().size(), 100);
  CHECK_EQ_INT(gManifest.assetsByCategory("bgm").size(), 31);
  CHECK_EQ_INT(gManifest.assetsByCategory("me").size(), 6);
  CHECK_EQ_INT(gManifest.assetsByCategory("se").size(), 144);
  CHECK_EQ_INT(gManifest.assetsByCategory("voice").size(), 709);
  CHECK_EQ_INT(gManifest.assetsByCategory("nope").size(), 0);

  // Representative asset metadata and bus mapping (c10/d06).
  const CueAssetInfo* bgm010 = gManifest.findAsset("bgm/bgm010");
  CHECK(bgm010 != nullptr);
  if (bgm010 != nullptr) {
    CHECK(bgm010->name == "bgm010");
    CHECK(bgm010->category == "bgm");
    CHECK(bgm010->family == "bgm010");
    CHECK(bgm010->priority == "P0");
    CHECK_EQ_INT(bgm010->priorityScore, 3);
    CHECK(bgm010->confidence == "high");
    CHECK(bgm010->defaultLoop);
    CHECK(bgm010->bus == "BGM");
  }
  const CueAssetInfo* putGlass = gManifest.findAsset("se/PutGlass");
  CHECK(putGlass != nullptr);
  if (putGlass != nullptr) {
    CHECK(putGlass->category == "se");
    CHECK_EQ_INT(putGlass->priorityScore, 3);
    CHECK(!putGlass->defaultLoop);
    CHECK(putGlass->bus == "SFX");
  }
  const CueAssetInfo* blackout = gManifest.findAsset("se/Blackout");
  CHECK(blackout != nullptr);
  if (blackout != nullptr) {
    CHECK(blackout->priority == "P1");
    CHECK_EQ_INT(blackout->priorityScore, 2);
  }
  const CueAssetInfo* voice = gManifest.findAsset("voice/EVE_000_000");
  CHECK(voice != nullptr);
  if (voice != nullptr) {
    CHECK(voice->priority == "P2");
    CHECK_EQ_INT(voice->priorityScore, 1);
    CHECK(voice->confidence == "medium");
    CHECK(voice->bus == "Voice");
    CHECK(!voice->defaultLoop);
  }
  const CueAssetInfo* me001 = gManifest.findAsset("me/me001");
  CHECK(me001 != nullptr);
  if (me001 != nullptr) {
    CHECK(me001->category == "me");
    CHECK(me001->bus == "SFX");
  }
  const CueAssetInfo* loopSe = gManifest.findAsset("se/SoulAura_Loop");
  CHECK(loopSe != nullptr);
  if (loopSe != nullptr) {
    CHECK(loopSe->defaultLoop);
    CHECK(loopSe->bus == "SFX");
  }
  CHECK(gManifest.findAsset("se/DoesNotExist") == nullptr);
  CHECK(gManifest.findAsset("bgm") == nullptr);

  // Mix configuration (c10 defaults).
  const MixConfig& mix = gManifest.mix();
  CHECK_EQ_INT(mix.sampleRate, 48000);
  CHECK_EQ_INT(mix.channels, 2);
  CHECK_EQ_INT(mix.busGains.size(), 5);
  CHECK_NEAR(mix.busGains.at("Master"), 1.0, 0.0);
  CHECK_NEAR(mix.busGains.at("BGM"), 1.0, 0.0);
  CHECK_NEAR(mix.busGains.at("SFX"), 1.0, 0.0);
  CHECK_NEAR(mix.busGains.at("Voice"), 1.0, 0.0);
  CHECK_NEAR(mix.busGains.at("UI"), 1.0, 0.0);
  CHECK_EQ_INT(mix.bgmSlots.size(), 2);
  CHECK(mix.bgmSlots[0] == "A");
  CHECK(mix.bgmSlots[1] == "B");
  CHECK_NEAR(mix.bgmFadeInMs, 100.0f, 1e-6);
  CHECK_NEAR(mix.bgmCrossfadeMs, 400.0f, 1e-6);
  CHECK_EQ_INT(mix.fadeQuantumFrames, 64);
  CHECK_EQ_INT(mix.sePoolSize, 16);
  CHECK_EQ_INT(mix.sePoolMaxSize, 24);
  CHECK_EQ_INT(mix.sePoolMaxPerCue, 4);
  CHECK_EQ_INT(mix.voiceSlots, 2);
  CHECK_EQ_INT(mix.ducking.size(), 1);
  if (mix.ducking.size() == 1) {
    const DuckRuleConfig& rule = mix.ducking[0];
    CHECK(rule.id == "voice_active");
    CHECK(rule.trigger == "voice_active");
    CHECK(rule.target == "BGM");
    CHECK_NEAR(rule.gain, kDuckGain, 1e-6);
    CHECK_NEAR(rule.attackMs, 50.0f, 1e-6);
    CHECK_NEAR(rule.releaseMs, 250.0f, 1e-6);
    CHECK_EQ_INT(rule.priority, 30);
  }

  // SoundClass -> bus mapping and non-wave control assets.
  const auto& scBuses = gManifest.soundClassBuses();
  CHECK_EQ_INT(scBuses.size(), 4);
  CHECK(scBuses.at("SC_Master") == "Master");
  CHECK(scBuses.at("SC_BGM") == "BGM");
  CHECK(scBuses.at("SC_SE") == "SFX");
  CHECK(scBuses.at("SC_Voice") == "Voice");

  const auto& controls = gManifest.controls();
  CHECK_EQ_INT(controls.size(), 11);
  CHECK(controls.at("master/SC_Master") == "sound_class");
  CHECK(controls.at("master/SC_BGM") == "sound_class");
  CHECK(controls.at("master/SC_SE") == "sound_class");
  CHECK(controls.at("master/SC_Voice") == "sound_class");
  CHECK(controls.at("master/SMix_UserSettings") == "sound_mix");
  CHECK(controls.at("attenuation/SA_Seach_Soul") == "attenuation");
  size_t presetCount = 0;
  for (const auto& entry : controls) {
    if (entry.second == "voice_effect_preset") {
      ++presetCount;
    }
  }
  CHECK_EQ_INT(presetCount, 5);
  CHECK_EQ_INT(controls.count("SEP_VoiceAbyss_Reverb"), 0);

  // Name collisions, families and numbered SE groups.
  const auto& collisions = gManifest.nameCollisions();
  CHECK_EQ_INT(collisions.size(), 4);
  const char* collisionNames[4] = {"BATTLE_TRICK_PUKEYKISS_000", "BATTLE_TRICK_PUKEYKISS_010",
                                   "BATTLE_TRICK_PUKEYKISS_020", "BATTLE_TRICK_PUKEYKISS_030"};
  for (const char* name : collisionNames) {
    CHECK(collisions.count(name) == 1);
    const std::vector<const CueAssetInfo*> matches = gManifest.findAssetsByName(name);
    CHECK_EQ_INT(matches.size(), 2);
    if (matches.size() == 2) {
      CHECK(matches[0]->category == "se");
      CHECK(matches[1]->category == "voice");
    }
  }
  CHECK_EQ_INT(gManifest.findAssetsByName("PutGlass").size(), 1);
  CHECK_EQ_INT(gManifest.findAssetsByName("EVE_000_000").size(), 1);
  CHECK_EQ_INT(gManifest.findAssetsByName("NotAnAsset").size(), 0);

  const auto& bgmFamilies = gManifest.bgmFamilies();
  CHECK_EQ_INT(bgmFamilies.size(), 21);
  CHECK_EQ_INT(bgmFamilies.at("bgm020").size(), 3);
  CHECK_EQ_INT(bgmFamilies.at("bgm010").size(), 1);

  const auto& numberedGroups = gManifest.seNumberedGroups();
  CHECK_EQ_INT(numberedGroups.size(), 2);
  CHECK_EQ_INT(numberedGroups.at("Baccuhs_NumberDown").size(), 9);
  CHECK_EQ_INT(numberedGroups.at("Baccuhs_NumberUp").size(), 9);
  CHECK(numberedGroups.at("Baccuhs_NumberUp").front() == "se/Baccuhs_NumberUp_1");
  CHECK(numberedGroups.at("Baccuhs_NumberDown").back() == "se/Baccuhs_NumberDown_9");

  // Mapping coverage: union of resolveCueAssets() over all 100 cues.
  std::set<std::string> mapped;
  for (const auto& entry : gManifest.cues()) {
    const std::vector<std::string> assets = gManifest.resolveCueAssets(entry.first);
    CHECK(!assets.empty());
    for (const std::string& id : assets) {
      CHECK(gManifest.findAsset(id) != nullptr);
      mapped.insert(id);
    }
  }
  CHECK_EQ_INT(mapped.size(), 790);
  CHECK_EQ_INT(mapped.size(), summary.mappedAssets);

  // Unresolved/unmapped waves: 100 total = 19 bgm + 53 se + 28 voice + 0 me.
  const std::vector<std::string>& unmapped = gManifest.unmappedWaves();
  CHECK_EQ_INT(unmapped.size(), 100);
  CHECK_EQ_INT(unmapped.size(), summary.unmappedWaves);
  std::map<std::string, size_t> unmappedByCategory;
  std::set<std::string> unmappedSet;
  for (const std::string& id : unmapped) {
    const CueAssetInfo* info = gManifest.findAsset(id);
    CHECK(info != nullptr);
    if (info != nullptr) {
      ++unmappedByCategory[info->category];
    }
    CHECK(mapped.count(id) == 0);
    unmappedSet.insert(id);
  }
  CHECK_EQ_INT(unmappedByCategory["bgm"], 19);
  CHECK_EQ_INT(unmappedByCategory["se"], 53);
  CHECK_EQ_INT(unmappedByCategory["me"], 0);
  CHECK_EQ_INT(unmappedByCategory["voice"], 28);
  for (const auto& entry : gManifest.assets()) {
    if (mapped.count(entry.first) == 0) {
      CHECK(unmappedSet.count(entry.first) == 1);
    }
  }
  CHECK(unmappedSet.count("bgm/bgm020-1") == 1);
  CHECK(unmappedSet.count("se/ExpGauge_Loop") == 1);
  CHECK(unmappedSet.count("se/SoulAura_Loop") == 1);
  CHECK(unmappedSet.count("se/PutGlass") == 0);

  const std::vector<std::string>& unreferenced = gManifest.unreferencedAssets();
  CHECK_EQ_INT(unreferenced.size(), 14);
  CHECK_EQ_INT(unreferenced.size(), summary.unreferencedAssets);
  CHECK(std::find(unreferenced.begin(), unreferenced.end(), "se/TextNext") != unreferenced.end());
  CHECK(std::find(unreferenced.begin(), unreferenced.end(), "voice/EVE_020_000") !=
        unreferenced.end());
  CHECK(std::find(unreferenced.begin(), unreferenced.end(), "voice/EVE_270_020") !=
        unreferenced.end());

  const std::vector<std::string>& unresolvedSc = gManifest.unresolvedSoundClass();
  CHECK_EQ_INT(unresolvedSc.size(), 4);
  CHECK_EQ_INT(unresolvedSc.size(), summary.unresolvedSoundClass);
  CHECK(std::find(unresolvedSc.begin(), unresolvedSc.end(), "se/Footstep_Bar_L") !=
        unresolvedSc.end());
  CHECK(std::find(unresolvedSc.begin(), unresolvedSc.end(), "se/Footstep_Toilet_R") !=
        unresolvedSc.end());
}

// ---------------------------------------------------------------------------
// Tests: SC SoundCue and CS EventScript mapping
// ---------------------------------------------------------------------------

void testScCueMapping() {
  CHECK(gManifestLoaded);

  const auto& cues = gManifest.cues();
  size_t scCount = 0;
  size_t csCount = 0;
  for (const auto& entry : cues) {
    if (entry.second.isSoundCue()) {
      ++scCount;
      CHECK(entry.second.source == "SC");
      CHECK(entry.second.kind == "sound_cue");
    } else {
      ++csCount;
      CHECK(entry.second.isEventScript());
      CHECK(entry.second.source == "CS");
      CHECK(entry.second.kind == "event_script");
    }
  }
  CHECK_EQ_INT(scCount, 5);
  CHECK_EQ_INT(csCount, 95);

  const CueDefinition* bgm010Once = gManifest.findCue("SC_bgm010_Once");
  CHECK(bgm010Once != nullptr);
  if (bgm010Once != nullptr) {
    CHECK(bgm010Once->category == "bgm");
    CHECK(bgm010Once->bus == "BGM");
    CHECK(bgm010Once->mode == "once");
    CHECK_EQ_INT(bgm010Once->variants.size(), 1);
    CHECK(bgm010Once->variants[0] == "bgm/bgm010");
    CHECK_EQ_INT(bgm010Once->nodes.size(), 1);
    CHECK(bgm010Once->nodes[0] == "SoundNodeWavePlayer");
    CHECK(bgm010Once->switchParams.empty());
    CHECK_EQ_INT(bgm010Once->csRefs.size(), 1);
    CHECK(bgm010Once->csRefs[0] == "CS_EVENT_END02_00");
  }
  const std::vector<std::string> bgm010Resolved = gManifest.resolveCueAssets("SC_bgm010_Once");
  CHECK_EQ_INT(bgm010Resolved.size(), 1);
  CHECK(bgm010Resolved[0] == "bgm/bgm010");

  const CueDefinition* bgm210Once = gManifest.findCue("SC_bgm210_Once");
  CHECK(bgm210Once != nullptr);
  if (bgm210Once != nullptr) {
    CHECK(bgm210Once->category == "bgm");
    CHECK(bgm210Once->bus == "BGM");
    CHECK(bgm210Once->mode == "once");
    CHECK_EQ_INT(bgm210Once->variants.size(), 1);
    CHECK(bgm210Once->variants[0] == "bgm/bgm210");
    CHECK_EQ_INT(bgm210Once->csRefs.size(), 1);
    CHECK(bgm210Once->csRefs[0] == "CS_EVENT_END10_00");
  }
  const std::vector<std::string> bgm210Resolved = gManifest.resolveCueAssets("SC_bgm210_Once");
  CHECK_EQ_INT(bgm210Resolved.size(), 1);
  CHECK(bgm210Resolved[0] == "bgm/bgm210");

  const CueDefinition* countDown = gManifest.findCue("SC_MainGame_Board_Count_Down");
  CHECK(countDown != nullptr);
  if (countDown != nullptr) {
    CHECK(countDown->category == "se");
    CHECK(countDown->bus == "SFX");
    CHECK(countDown->mode == "variants");
    CHECK_EQ_INT(countDown->variants.size(), 9);
    for (size_t i = 0; i < countDown->variants.size(); ++i) {
      CHECK(countDown->variants[i] ==
            "se/Baccuhs_NumberDown_" + std::to_string(i + 1));
    }
    CHECK_EQ_INT(countDown->switchParams.size(), 1);
    CHECK(countDown->switchParams[0] == "Index");
    CHECK_EQ_INT(countDown->nodes.size(), 2);
    CHECK(countDown->csRefs.empty());
  }
  const std::vector<std::string> countDownResolved =
      gManifest.resolveCueAssets("SC_MainGame_Board_Count_Down");
  CHECK_EQ_INT(countDownResolved.size(), 9);
  CHECK(countDownResolved.front() == "se/Baccuhs_NumberDown_1");
  CHECK(countDownResolved.back() == "se/Baccuhs_NumberDown_9");

  const CueDefinition* countUp = gManifest.findCue("SC_MainGame_Board_Count_Up");
  CHECK(countUp != nullptr);
  if (countUp != nullptr) {
    CHECK(countUp->category == "se");
    CHECK(countUp->bus == "SFX");
    CHECK(countUp->mode == "variants");
    CHECK_EQ_INT(countUp->variants.size(), 9);
    for (size_t i = 0; i < countUp->variants.size(); ++i) {
      CHECK(countUp->variants[i] == "se/Baccuhs_NumberUp_" + std::to_string(i + 1));
    }
    CHECK_EQ_INT(countUp->csRefs.size(), 4);
    CHECK(std::find(countUp->csRefs.begin(), countUp->csRefs.end(), "CS_EVENT_040_01") !=
          countUp->csRefs.end());
    CHECK(std::find(countUp->csRefs.begin(), countUp->csRefs.end(), "CS_EVENT_070_01") !=
          countUp->csRefs.end());
    CHECK(std::find(countUp->csRefs.begin(), countUp->csRefs.end(), "CS_EVENT_220_01") !=
          countUp->csRefs.end());
    CHECK(std::find(countUp->csRefs.begin(), countUp->csRefs.end(), "CS_EVENT_END08_00") !=
          countUp->csRefs.end());
  }

  const CueDefinition* footstep = gManifest.findCue("SC_MainGame_Serach_FootStep");
  CHECK(footstep != nullptr);
  if (footstep != nullptr) {
    CHECK(footstep->category == "se");
    CHECK(footstep->bus == "SFX");
    CHECK(footstep->mode == "variants");
    CHECK_EQ_INT(footstep->variants.size(), 4);
    CHECK(footstep->variants[0] == "se/Footstep_Bar_L");
    CHECK(footstep->variants[1] == "se/Footstep_Bar_R");
    CHECK(footstep->variants[2] == "se/Footstep_Toilet_L");
    CHECK(footstep->variants[3] == "se/Footstep_Toilet_R");
    CHECK_EQ_INT(footstep->switchParams.size(), 1);
    CHECK(footstep->switchParams[0] == "IsRightType");
    CHECK(footstep->csRefs.empty());
  }

  CHECK(gManifest.findCue("SC_DoesNotExist") == nullptr);
  CHECK(gManifest.resolveCueAssets("SC_DoesNotExist").empty());
  CHECK(gManifest.resolveCueAssets("CS_DoesNotExist").empty());

  // CS EventScript cue definitions.
  const CueDefinition* battleStart = gManifest.findCue("CS_Battle_Start");
  CHECK(battleStart != nullptr);
  if (battleStart != nullptr) {
    CHECK(battleStart->category == "me");
    CHECK(battleStart->bus.empty());
    CHECK(battleStart->package == "EventScript/Battle");
    CHECK(battleStart->refs.bgm.empty());
    CHECK(battleStart->refs.se.empty());
    CHECK_EQ_INT(battleStart->refs.me.size(), 1);
    CHECK(battleStart->refs.me[0] == "me/me008");
    CHECK(battleStart->refs.voice.empty());
    CHECK(battleStart->refs.cues.empty());
    CHECK(battleStart->refs.hasAnyAsset());
  }
  const std::vector<std::string> battleStartResolved =
      gManifest.resolveCueAssets("CS_Battle_Start");
  CHECK_EQ_INT(battleStartResolved.size(), 1);
  CHECK(battleStartResolved[0] == "me/me008");

  const CueDefinition* newGame = gManifest.findCue("CS_Title_NewGame");
  CHECK(newGame != nullptr);
  if (newGame != nullptr) {
    CHECK(newGame->category == "voice");
    CHECK_EQ_INT(newGame->refs.voice.size(), 1);
    CHECK(newGame->refs.voice[0] == "voice/SYS_NEWGAME_000");
  }

  // Nested SoundCue expansion: direct refs first (bgm, se, me, voice), then
  // deduplicated nested SC variants.
  const CueDefinition* event040 = gManifest.findCue("CS_EVENT_040_01");
  CHECK(event040 != nullptr);
  if (event040 != nullptr) {
    CHECK(event040->category == "voice");
    CHECK_EQ_INT(event040->refs.voice.size(), 2);
    CHECK_EQ_INT(event040->refs.cues.size(), 1);
    CHECK(event040->refs.cues[0] == "SC_MainGame_Board_Count_Up");
  }
  const std::vector<std::string> event040Resolved =
      gManifest.resolveCueAssets("CS_EVENT_040_01");
  CHECK_EQ_INT(event040Resolved.size(), 11);
  if (event040Resolved.size() == 11) {
    CHECK(event040Resolved[0] == "voice/EVE_040_020");
    CHECK(event040Resolved[1] == "voice/EVE_040_030");
    CHECK(event040Resolved[2] == "se/Baccuhs_NumberUp_1");
    CHECK(event040Resolved[10] == "se/Baccuhs_NumberUp_9");
  }

  const CueDefinition* eventEnd02 = gManifest.findCue("CS_EVENT_END02_00");
  CHECK(eventEnd02 != nullptr);
  if (eventEnd02 != nullptr) {
    CHECK(eventEnd02->category == "mixed");
    CHECK_EQ_INT(eventEnd02->refs.bgm.size(), 1);
    CHECK_EQ_INT(eventEnd02->refs.se.size(), 6);
    CHECK_EQ_INT(eventEnd02->refs.voice.size(), 9);
    CHECK_EQ_INT(eventEnd02->refs.cues.size(), 1);
    CHECK(eventEnd02->refs.cues[0] == "SC_bgm010_Once");
  }
  const std::vector<std::string> eventEnd02Resolved =
      gManifest.resolveCueAssets("CS_EVENT_END02_00");
  CHECK_EQ_INT(eventEnd02Resolved.size(), 17);
  if (eventEnd02Resolved.size() == 17) {
    CHECK(eventEnd02Resolved[0] == "bgm/bgm160");
    CHECK(eventEnd02Resolved[1] == "se/CloseBarDoor");
    CHECK(eventEnd02Resolved[7] == "voice/END_020_VOICE");
    CHECK(eventEnd02Resolved[16] == "bgm/bgm010");
  }

  // Deduplication: CS_EVENT_END10_00 directly references bgm/bgm210 and also
  // nests SC_bgm210_Once (same asset must appear once only).
  const CueDefinition* eventEnd10 = gManifest.findCue("CS_EVENT_END10_00");
  CHECK(eventEnd10 != nullptr);
  if (eventEnd10 != nullptr) {
    CHECK_EQ_INT(eventEnd10->refs.bgm.size(), 2);
    CHECK(std::find(eventEnd10->refs.bgm.begin(), eventEnd10->refs.bgm.end(), "bgm/bgm210") !=
          eventEnd10->refs.bgm.end());
    CHECK_EQ_INT(eventEnd10->refs.cues.size(), 1);
  }
  const std::vector<std::string> eventEnd10Resolved =
      gManifest.resolveCueAssets("CS_EVENT_END10_00");
  CHECK_EQ_INT(eventEnd10Resolved.size(), 8);
  size_t bgm210Count = 0;
  for (const std::string& id : eventEnd10Resolved) {
    if (id == "bgm/bgm210") {
      ++bgm210Count;
    }
  }
  CHECK_EQ_INT(bgm210Count, 1);

  const CueDefinition* trickKiss = gManifest.findCue("CS_Trick_PukeyKiss");
  CHECK(trickKiss != nullptr);
  if (trickKiss != nullptr) {
    CHECK(trickKiss->category == "mixed");
    CHECK_EQ_INT(trickKiss->refs.se.size(), 5);
    CHECK_EQ_INT(trickKiss->refs.voice.size(), 4);
  }
  const std::vector<std::string> trickResolved = gManifest.resolveCueAssets("CS_Trick_PukeyKiss");
  CHECK_EQ_INT(trickResolved.size(), 9);
  CHECK(std::find(trickResolved.begin(), trickResolved.end(),
                  "se/BATTLE_TRICK_PUKEYKISS_000") != trickResolved.end());
  CHECK(std::find(trickResolved.begin(), trickResolved.end(),
                  "voice/BATTLE_TRICK_PUKEYKISS_001") != trickResolved.end());
}

// ---------------------------------------------------------------------------
// Tests: controller lookup/resolution errors and lifecycle helpers
// ---------------------------------------------------------------------------

void testControllerLookupAndResolution() {
  CHECK(gManifestLoaded);

  // Unloaded controller: every playback/transport call is rejected cleanly.
  CueController unloaded;
  CHECK(!unloaded.isLoaded());
  CHECK(unloaded.findCue("SC_bgm010_Once") == nullptr);
  CHECK(unloaded.resolveCue("SC_bgm010_Once").empty());
  const PlayOptions defaultOptions;
  const PlayResult unloadedResults[5] = {
      unloaded.playCue("SC_bgm010_Once", defaultOptions),
      unloaded.playAsset("se/PutGlass", defaultOptions),
      unloaded.playBgm("bgm/bgm010", defaultOptions),
      unloaded.playSe("se/PutGlass", defaultOptions),
      unloaded.playVoice("voice/EVE_000_000", defaultOptions),
  };
  for (const PlayResult& result : unloadedResults) {
    CHECK(result.status == CueStatus::ManifestNotLoaded);
    CHECK(!result.ok());
    CHECK_EQ_INT(result.playbackId, 0);
    CHECK(result.mixerVoice == kInvalidVoiceHandle);
    CHECK(result.resolvedAssetId.empty());
  }
  CHECK(!unloaded.stopBgm(BgmSlot::A, 0.0f));
  CHECK(!unloaded.stopBgm(BgmSlot::Auto, 0.0f));
  CHECK(!unloaded.setBgmPaused(BgmSlot::A, true));
  CHECK(!unloaded.setBgmPaused(BgmSlot::Auto, true));
  CHECK(!unloaded.stopSe(1, 0.0f));
  CHECK(!unloaded.stopVoice(1, 0.0f));
  unloaded.stopAllBgm(0.0f);
  unloaded.stopAllSe();
  unloaded.stopAllVoices();
  CHECK(unloaded.events().empty());
  CHECK_EQ_INT(unloaded.activeBgmCount(), 0);
  CHECK_EQ_INT(unloaded.activeSeCount(), 0);
  CHECK_EQ_INT(unloaded.activeVoiceCount(), 0);
  CHECK(!unloaded.voicePrimaryActive());
  CHECK(!unloaded.voiceQueued());
  CHECK(!unloaded.configureSePool(2, 1));
  CHECK(!unloaded.clearDuckTrigger("x"));
  CHECK(!unloaded.setDuckTrigger("x", BusId::BGM, 0.5f, 1, 10.0f, 10.0f));
  CHECK(!unloaded.setDuckTriggerActive("x", true));
  CHECK(!unloaded.hasDuckTrigger("voice_active"));
  CHECK(!unloaded.isDuckTriggerActive("voice_active"));
  CHECK_EQ_INT(unloaded.duckTriggerCount(), 0);
  CHECK_NEAR(unloaded.duckFactor(), 1.0, 0.0);
  CHECK_NEAR(unloaded.duckFactor(BusId::BGM), 1.0, 0.0);
  unloaded.clearAllDuckTriggers();
  const std::vector<float> silent = render(unloaded, 16);
  CHECK(allZero(silent));
  CHECK_EQ_INT(unloaded.frameClock(), 0);
  CHECK_EQ_INT(unloaded.stats().framesRendered, 0);

  // Loaded controller, no provider assets yet.
  MemoryCueAssetProvider emptyProvider;
  CueController controller;
  CHECK(initController(controller, &emptyProvider));
  CHECK(controller.sampleRate() == kMixSampleRate);
  CHECK_EQ_INT(controller.quantumFrames(), 64);
  CHECK_EQ_INT(controller.sePoolCapacity(), 16);
  CHECK_EQ_INT(controller.sePoolMaxPerCue(), 4);
  CHECK_NEAR(controller.baseBusGain(BusId::Master), 1.0, 0.0);
  CHECK_NEAR(controller.baseBusGain(BusId::BGM), 1.0, 0.0);
  CHECK_NEAR(controller.baseBusGain(BusId::SFX), 1.0, 0.0);
  CHECK_NEAR(controller.baseBusGain(BusId::Voice), 1.0, 0.0);
  CHECK_NEAR(controller.baseBusGain(BusId::UI), 1.0, 0.0);
  CHECK_NEAR(controller.baseBusGain(BusId::Count), 0.0, 0.0);
  CHECK_NEAR(controller.busGain(BusId::BGM), 1.0, 0.0);
  CHECK_NEAR(controller.busGain(BusId::Count), 0.0, 0.0);
  CHECK_NEAR(controller.mixer().busVolume(BusId::BGM), 1.0, 0.0);
  CHECK_NEAR(controller.duckFactor(), 1.0, 0.0);
  CHECK_NEAR(controller.duckFactor(BusId::SFX), 1.0, 0.0);
  CHECK_NEAR(controller.duckFactor(BusId::Count), 1.0, 0.0);
  CHECK(controller.hasDuckTrigger("voice_active"));
  CHECK(!controller.isDuckTriggerActive("voice_active"));
  CHECK_EQ_INT(controller.duckTriggerCount(), 1);
  CHECK_EQ_INT(controller.frameClock(), 0);
  CHECK_EQ_INT(controller.stats().framesRendered, 0);
  CHECK(controller.events().empty());

  const CueDefinition* cue = controller.findCue("SC_MainGame_Board_Count_Down");
  CHECK(cue != nullptr);
  CHECK(controller.resolveCue("SC_MainGame_Board_Count_Down") ==
        gManifest.resolveCueAssets("SC_MainGame_Board_Count_Down"));
  CHECK(controller.findCue("CS_EVENT_END02_00") != nullptr);
  CHECK(controller.findCue("UnknownCue") == nullptr);
  CHECK(controller.resolveCue("UnknownCue").empty());

  // Argument and lookup failures.
  CHECK(controller.playCue("").status == CueStatus::InvalidArgument);
  CHECK(controller.playAsset("").status == CueStatus::InvalidArgument);
  CHECK(controller.playCue("SC_DoesNotExist").status == CueStatus::CueNotFound);
  CHECK(controller.playCue("CS_DoesNotExist").status == CueStatus::CueNotFound);
  CHECK(controller.playSe("se/DoesNotExist").status == CueStatus::CueNotFound);
  CHECK(controller.playBgm("PutGlass").status == CueStatus::WrongCategory);
  CHECK(controller.playSe("bgm/bgm010").status == CueStatus::WrongCategory);
  CHECK(controller.playSe("SC_bgm010_Once").status == CueStatus::WrongCategory);
  CHECK(controller.playVoice("se/PutGlass").status == CueStatus::WrongCategory);
  CHECK(controller.playVoice("me/me001").status == CueStatus::WrongCategory);
  CHECK(controller.playSe("voice/EVE_000_000").status == CueStatus::WrongCategory);
  {
    const PlayResult r = controller.playCue("CS_Battle_Win");
    CHECK(r.status == CueStatus::NotPlayable);
    CHECK(r.resolvedCueName == "CS_Battle_Win");
    CHECK(r.resolvedAssetId.empty());
  }
  CHECK(controller.playCue("CS_Title_NewGame").status == CueStatus::NotPlayable);
  CHECK(controller.playAsset("master/SC_BGM").status == CueStatus::NotPlayable);
  CHECK(controller.playSe("master/SC_SE").status == CueStatus::NotPlayable);
  CHECK(controller.playAsset("master/SMix_UserSettings").status == CueStatus::NotPlayable);
  CHECK(controller.playSe("BATTLE_TRICK_PUKEYKISS_000").status == CueStatus::AssetAmbiguous);
  CHECK(controller.playVoice("BATTLE_TRICK_PUKEYKISS_020").status == CueStatus::AssetAmbiguous);
  {
    PlayOptions bad;
    bad.variantIndex = 1; // SC_bgm010_Once has exactly one variant
    const PlayResult r = controller.playCue("SC_bgm010_Once", bad);
    CHECK(r.status == CueStatus::InvalidArgument);
    CHECK_EQ_INT(r.playbackId, 0);
  }

  // Mapped assets without converted PCM/streams report AssetUnavailable.
  const PlayResult missingBgm = controller.playBgm("bgm/bgm010");
  CHECK(missingBgm.status == CueStatus::AssetUnavailable);
  CHECK(missingBgm.resolvedAssetId == "bgm/bgm010");
  CHECK_EQ_INT(missingBgm.playbackId, 0);
  CHECK_EQ_INT(controller.stats().missingAssets, 1);
  CHECK_EQ_INT(emptyProvider.streamOpens("bgm/bgm010"), 1);
  const PlayResult missingSe = controller.playSe("PutGlass");
  CHECK(missingSe.status == CueStatus::AssetUnavailable);
  CHECK(missingSe.resolvedAssetId == "se/PutGlass");
  CHECK_EQ_INT(controller.stats().missingAssets, 2);
  CHECK_EQ_INT(emptyProvider.clipLoads("se/PutGlass"), 1);
  const PlayResult missingVoice = controller.playVoice("voice/EVE_000_000");
  CHECK(missingVoice.status == CueStatus::AssetUnavailable);
  CHECK_EQ_INT(controller.stats().missingAssets, 3);
  CHECK_EQ_INT(emptyProvider.clipLoads("voice/EVE_000_000"), 1);
  CHECK_EQ_INT(emptyProvider.totalStreamOpens(), 1);
  CHECK_EQ_INT(emptyProvider.totalClipLoads(), 2);
  CHECK_EQ_INT(controller.mixer().activeVoiceCount(), 0);
  CHECK_EQ_INT(controller.stats().bgmStarted, 0);
  CHECK_EQ_INT(controller.stats().seStarted, 0);
  CHECK_EQ_INT(controller.stats().voiceStarted, 0);
  CHECK(controller.events().empty());

  // Null provider.
  {
    CueController noProvider;
    CHECK(initController(noProvider, nullptr));
    CHECK(noProvider.playSe("se/PutGlass").status == CueStatus::AssetUnavailable);
    CHECK(noProvider.playBgm("bgm/bgm010").status == CueStatus::AssetUnavailable);
    CHECK(noProvider.playVoice("voice/EVE_000_000").status == CueStatus::AssetUnavailable);
    CHECK_EQ_INT(noProvider.stats().missingAssets, 3);
    CHECK(noProvider.events().empty());
  }

  // Provider with synthetic clips: unique bare names and category-qualified IDs.
  MemoryCueAssetProvider provider;
  putConstClip(provider, "se/PutGlass", 128, 0.2f);
  putConstClip(provider, "se/BATTLE_TRICK_PUKEYKISS_000", 128, 0.2f);
  putConstClip(provider, "voice/BATTLE_TRICK_PUKEYKISS_000", 128, 0.3f);
  putConstClip(provider, "voice/EVE_000_000", 128, 0.3f);
  putConstStream(provider, "bgm/bgm010", 48000, 0.25f);
  putConstStream(provider, "bgm/bgm210", 48000, 0.25f);
  CueController loaded;
  CHECK(initController(loaded, &provider));

  {
    const PlayResult r = loaded.playSe("PutGlass");
    CHECK(r.ok());
    CHECK(r.status == CueStatus::Ok);
    CHECK(r.resolvedAssetId == "se/PutGlass");
    CHECK(r.resolvedCueName.empty());
    CHECK_EQ_INT(r.variantIndex, 0);
    CHECK(r.playbackId != 0);
    CHECK(r.mixerVoice != kInvalidVoiceHandle);
    CHECK(r.slot == BgmSlot::Auto);
    CHECK_EQ_INT(loaded.activeSeCount(), 1);
    CHECK_EQ_INT(provider.clipLoads("se/PutGlass"), 1);
    CHECK_EQ_INT(loaded.stats().seStarted, 1);
    loaded.stopAllSe();
    CHECK_EQ_INT(loaded.activeSeCount(), 0);
  }
  {
    const PlayResult r = loaded.playSe("se/BATTLE_TRICK_PUKEYKISS_000");
    CHECK(r.ok());
    CHECK(r.resolvedAssetId == "se/BATTLE_TRICK_PUKEYKISS_000");
    loaded.stopAllSe();
  }
  {
    const PlayResult r = loaded.playVoice("voice/BATTLE_TRICK_PUKEYKISS_000");
    CHECK(r.ok());
    CHECK(r.resolvedAssetId == "voice/BATTLE_TRICK_PUKEYKISS_000");
    CHECK(loaded.voicePrimaryActive());
    loaded.stopAllVoices();
  }
  {
    const PlayResult r = loaded.playVoice("EVE_000_000");
    CHECK(r.ok());
    CHECK(r.resolvedAssetId == "voice/EVE_000_000");
    CHECK(loaded.voicePrimaryActive());
    loaded.stopAllVoices();
  }

  // SC once BGM cues: Auto never loops; ForceLoop overrides; bgm210 maps to bgm/bgm210.
  {
    PlayOptions opts;
    opts.fadeInMs = 0.0f;
    const PlayResult r = loaded.playCue("SC_bgm010_Once", opts);
    CHECK(r.ok());
    CHECK(r.resolvedAssetId == "bgm/bgm010");
    CHECK(r.resolvedCueName == "SC_bgm010_Once");
    CHECK(r.slot == BgmSlot::A);
    CHECK_EQ_INT(r.variantIndex, 0);
    CHECK_EQ_INT(loaded.stats().randomSelections, 0);
    const BgmSlotStatus statusA = loaded.bgmStatus(BgmSlot::A);
    CHECK(statusA.state == BgmSlotState::Playing);
    CHECK(statusA.once);
    CHECK(statusA.assetId == "bgm/bgm010");
    CHECK(statusA.cueName == "SC_bgm010_Once");
    CHECK(statusA.playbackId == r.playbackId);
    CHECK_NEAR(statusA.currentGain, 1.0, 0.0);
    CHECK_EQ_INT(loaded.activeBgmCount(), 1);
    loaded.stopAllBgm(0.0f);
    CHECK_EQ_INT(loaded.activeBgmCount(), 0);
  }
  {
    PlayOptions opts;
    opts.fadeInMs = 0.0f;
    opts.loop = LoopMode::ForceLoop;
    const PlayResult r = loaded.playCue("SC_bgm210_Once", opts);
    CHECK(r.ok());
    CHECK(r.resolvedAssetId == "bgm/bgm210");
    CHECK(r.slot == BgmSlot::A);
    CHECK(!loaded.bgmStatus(BgmSlot::A).once);
    loaded.stopAllBgm(0.0f);
  }
  {
    PlayOptions opts;
    opts.fadeInMs = 0.0f;
    const PlayResult r = loaded.playBgm("bgm/bgm010", opts);
    CHECK(r.ok());
    CHECK(!loaded.bgmStatus(BgmSlot::A).once);
    CHECK(loaded.bgmStatus(BgmSlot::A).cueName.empty());
    loaded.stopAllBgm(0.0f);
  }
  {
    PlayOptions opts;
    opts.fadeInMs = 0.0f;
    opts.loop = LoopMode::Once;
    const PlayResult r = loaded.playBgm("bgm/bgm010", opts);
    CHECK(r.ok());
    CHECK(loaded.bgmStatus(BgmSlot::A).once);
    loaded.stopAllBgm(0.0f);
  }

  // init() resets playback state, stats, events and random seed.
  loaded.setRandomSeed(42);
  CHECK_EQ_INT(loaded.randomSeed(), 42);
  loaded.playSe("PutGlass");
  CHECK(loaded.frameClock() == 0);
  CHECK(initController(loaded, &provider));
  CHECK_EQ_INT(loaded.stats().seStarted, 0);
  CHECK_EQ_INT(loaded.stats().missingAssets, 0);
  CHECK_EQ_INT(loaded.stats().randomSelections, 0);
  CHECK(loaded.events().empty());
  CHECK_EQ_INT(loaded.frameClock(), 0);
  CHECK_EQ_INT(loaded.activeSeCount(), 0);
  CHECK_EQ_INT(loaded.activeBgmCount(), 0);
  CHECK_EQ_INT(loaded.activeVoiceCount(), 0);
  CHECK_EQ_INT(loaded.duckTriggerCount(), 1);
  CHECK_EQ_INT(loaded.randomSeed(), 0x5EED1234C0FFEE01ULL);
  CHECK(loaded.takeEvents().empty());
}

// ---------------------------------------------------------------------------
// Tests: SC variant selection (deterministic RNG, no immediate repeat, limits)
// ---------------------------------------------------------------------------

void putVariantClips(MemoryCueAssetProvider& provider, const std::string& cueName,
                     size_t frames = 64) {
  const CueDefinition* cue = gManifest.findCue(cueName);
  CHECK(cue != nullptr);
  if (cue == nullptr) {
    return;
  }
  for (const std::string& variant : cue->variants) {
    putConstClip(provider, variant, frames, 0.05f);
  }
}

void testScVariantSelection() {
  CHECK(gManifestLoaded);
  const CueDefinition* countDown = gManifest.findCue("SC_MainGame_Board_Count_Down");
  const CueDefinition* countUp = gManifest.findCue("SC_MainGame_Board_Count_Up");
  const CueDefinition* footstep = gManifest.findCue("SC_MainGame_Serach_FootStep");
  CHECK(countDown != nullptr);
  CHECK(countUp != nullptr);
  CHECK(footstep != nullptr);
  if (countDown == nullptr || countUp == nullptr || footstep == nullptr) {
    return;
  }

  MemoryCueAssetProvider provider;
  putVariantClips(provider, "SC_MainGame_Board_Count_Down");
  putVariantClips(provider, "SC_MainGame_Board_Count_Up");
  putVariantClips(provider, "SC_MainGame_Serach_FootStep");

  CueController controllerA;
  CHECK(initController(controllerA, &provider));
  controllerA.setRandomSeed(1234567);
  CHECK_EQ_INT(controllerA.randomSeed(), 1234567);

  std::vector<size_t> sequenceA;
  sequenceA.reserve(36);
  for (size_t i = 0; i < 36; ++i) {
    const PlayResult r = controllerA.playSe("SC_MainGame_Board_Count_Down");
    CHECK(r.ok());
    CHECK(r.resolvedCueName == "SC_MainGame_Board_Count_Down");
    CHECK(r.variantIndex < countDown->variants.size());
    if (r.variantIndex >= countDown->variants.size()) {
      break;
    }
    CHECK(r.resolvedAssetId == countDown->variants[r.variantIndex]);
    CHECK(r.mixerVoice != kInvalidVoiceHandle);
    CHECK(r.playbackId != 0);
    if (i > 0) {
      CHECK(r.variantIndex != sequenceA.back()); // never repeats immediately
    }
    sequenceA.push_back(r.variantIndex);
    controllerA.stopAllSe();
  }
  CHECK_EQ_INT(sequenceA.size(), 36);
  CHECK_EQ_INT(controllerA.stats().randomSelections, 36);
  CHECK_EQ_INT(controllerA.stats().seStarted, 36);
  CHECK_EQ_INT(controllerA.stats().seStopped, 36);
  std::set<size_t> distinct(sequenceA.begin(), sequenceA.end());
  CHECK(distinct.size() >= 4);
  for (size_t index : distinct) {
    CHECK(index < countDown->variants.size());
  }

  // Same seed produces the exact same variant sequence.
  CueController controllerB;
  CHECK(initController(controllerB, &provider));
  controllerB.setRandomSeed(1234567);
  std::vector<size_t> sequenceB;
  for (size_t i = 0; i < 36; ++i) {
    const PlayResult r = controllerB.playSe("SC_MainGame_Board_Count_Down");
    CHECK(r.ok());
    sequenceB.push_back(r.variantIndex);
    controllerB.stopAllSe();
  }
  CHECK(sequenceB == sequenceA);

  // Different seed produces a different sequence.
  CueController controllerC;
  CHECK(initController(controllerC, &provider));
  controllerC.setRandomSeed(7654321);
  std::vector<size_t> sequenceC;
  for (size_t i = 0; i < 36; ++i) {
    const PlayResult r = controllerC.playSe("SC_MainGame_Board_Count_Down");
    CHECK(r.ok());
    sequenceC.push_back(r.variantIndex);
    controllerC.stopAllSe();
  }
  CHECK(sequenceC != sequenceA);

  // Explicit variantIndex is honored without consuming RNG or touching limits.
  {
    CueController explicitController;
    CHECK(initController(explicitController, &provider));
    explicitController.setRandomSeed(1234567);
    for (size_t i = 0; i < 5; ++i) {
      PlayOptions opts;
      opts.variantIndex = 6;
      const PlayResult r = explicitController.playSe("SC_MainGame_Board_Count_Down", opts);
      CHECK(r.ok());
      CHECK_EQ_INT(r.variantIndex, 6);
      CHECK(r.resolvedAssetId == "se/Baccuhs_NumberDown_7");
      explicitController.stopAllSe();
    }
    CHECK_EQ_INT(explicitController.stats().randomSelections, 0);
    std::vector<size_t> sequenceD;
    for (size_t i = 0; i < 36; ++i) {
      const PlayResult r = explicitController.playSe("SC_MainGame_Board_Count_Down");
      CHECK(r.ok());
      sequenceD.push_back(r.variantIndex);
      explicitController.stopAllSe();
    }
    CHECK(sequenceD == sequenceA);
    CHECK_EQ_INT(explicitController.stats().randomSelections, 36);

    PlayOptions upOpts;
    upOpts.variantIndex = 3;
    const PlayResult up = explicitController.playSe("SC_MainGame_Board_Count_Up", upOpts);
    CHECK(up.ok());
    CHECK(up.resolvedCueName == "SC_MainGame_Board_Count_Up");
    CHECK(up.resolvedAssetId == "se/Baccuhs_NumberUp_4");
    CHECK_EQ_INT(up.variantIndex, 3);
    explicitController.stopAllSe();

    PlayOptions footOpts;
    footOpts.variantIndex = 2;
    const PlayResult foot = explicitController.playSe("SC_MainGame_Serach_FootStep", footOpts);
    CHECK(foot.ok());
    CHECK(foot.resolvedAssetId == "se/Footstep_Toilet_L");
    CHECK_EQ_INT(foot.variantIndex, 2);
    explicitController.stopAllSe();

    footOpts.variantIndex = 4;
    const PlayResult bad = explicitController.playSe("SC_MainGame_Serach_FootStep", footOpts);
    CHECK(bad.status == CueStatus::InvalidArgument);
    CHECK_EQ_INT(bad.playbackId, 0);
    CHECK_EQ_INT(explicitController.activeSeCount(), 0);
    CHECK_EQ_INT(provider.clipLoads("se/Footstep_Toilet_L"), 1);
    CHECK_EQ_INT(explicitController.stats().randomSelections, 36);
  }

  // SoundCue "once" wrappers have a single variant: no RNG draw, no loop; an
  // explicit ForceLoop option overrides the once wrapper.
  {
    MemoryCueAssetProvider streamProvider;
    putConstStream(streamProvider, "bgm/bgm010", 192, 0.2f);
    putConstStream(streamProvider, "bgm/bgm210", 192, 0.2f);
    CueController streamController;
    CHECK(initController(streamController, &streamProvider));
    PlayOptions opts;
    opts.fadeInMs = 0.0f;
    const PlayResult once = streamController.playBgm("SC_bgm010_Once", opts);
    CHECK(once.ok());
    CHECK(once.resolvedCueName == "SC_bgm010_Once");
    CHECK(once.resolvedAssetId == "bgm/bgm010");
    CHECK_EQ_INT(once.variantIndex, 0);
    CHECK_EQ_INT(streamController.stats().randomSelections, 0);
    CHECK(streamController.bgmStatus(BgmSlot::A).once);
    streamController.stopAllBgm(0.0f);

    opts.loop = LoopMode::ForceLoop;
    const PlayResult loops = streamController.playBgm("SC_bgm010_Once", opts);
    CHECK(loops.ok());
    CHECK(!streamController.bgmStatus(BgmSlot::A).once);
    streamController.stopAllBgm(0.0f);
  }

  // ForceLoop on an SE variant cue keeps the clip looping past its length.
  {
    MemoryCueAssetProvider loopProvider;
    putVariantClips(loopProvider, "SC_MainGame_Board_Count_Down", 64);
    CueController loopController;
    CHECK(initController(loopController, &loopProvider));
    PlayOptions opts;
    opts.variantIndex = 0;
    opts.loop = LoopMode::ForceLoop;
    const PlayResult looped = loopController.playSe("SC_MainGame_Board_Count_Down", opts);
    CHECK(looped.ok());
    renderBlocks(loopController, 8); // 512 frames > 64-frame clip length
    CHECK_EQ_INT(loopController.activeSeCount(), 1);
    CHECK_EQ_INT(loopController.stats().seFinished, 0);
    loopController.stopAllSe();
    CHECK_EQ_INT(loopController.activeSeCount(), 0);
  }
}

// ---------------------------------------------------------------------------
// Tests: BGM fade-in, A/B slots, crossfade, explicit slots, pause/resume
// ---------------------------------------------------------------------------

void testBgmFadeAndSlots() {
  CHECK(gManifestLoaded);
  MemoryCueAssetProvider provider;
  putConstStream(provider, "bgm/bgm010", 120000, 0.5f, 100);
  putConstStream(provider, "bgm/bgm070", 120000, 0.25f, 73);
  putConstStream(provider, "bgm/bgm210", 120000, 0.4f, 0);
  CueController controller;
  CHECK(initController(controller, &provider));

  // --- Default 100 ms fade-in on slot A (4800 frames = 75 quanta).
  const PlayOptions play;
  const PlayResult first = controller.playBgm("bgm/bgm010", play);
  CHECK(first.ok());
  CHECK(first.resolvedAssetId == "bgm/bgm010");
  CHECK(first.resolvedCueName.empty());
  CHECK_EQ_INT(first.variantIndex, 0);
  CHECK(first.slot == BgmSlot::A);
  CHECK(first.playbackId != 0);
  CHECK(first.mixerVoice != kInvalidVoiceHandle);
  CHECK_EQ_INT(controller.activeBgmCount(), 1);
  CHECK_EQ_INT(provider.streamOpens("bgm/bgm010"), 1);
  CHECK_EQ_INT(controller.stats().bgmStarted, 1);
  {
    const BgmSlotStatus status = controller.bgmStatus(BgmSlot::A);
    CHECK(status.state == BgmSlotState::FadingIn);
    CHECK(status.playbackId == first.playbackId);
    CHECK(status.assetId == "bgm/bgm010");
    CHECK(status.cueName.empty());
    CHECK(!status.once);
    CHECK(!status.paused);
    CHECK(!status.hasOutgoing);
    CHECK_NEAR(status.currentGain, 0.0, 0.0);
    const BgmSlotStatus slotB = controller.bgmStatus(BgmSlot::B);
    CHECK(slotB.state == BgmSlotState::Idle);
    CHECK_EQ_INT(slotB.playbackId, 0);
    CHECK(controller.bgmStatus(BgmSlot::Auto).state == BgmSlotState::Idle);
  }
  {
    const std::vector<CueEvent> events = controller.takeEvents();
    CHECK_EQ_INT(events.size(), 1);
    if (events.size() == 1) {
      CHECK(events[0].type == CueEventType::BgmStarted);
      CHECK(events[0].playbackId == first.playbackId);
      CHECK_EQ_INT(events[0].frame, 0);
      CHECK(events[0].slot == BgmSlot::A);
      CHECK(events[0].assetId == "bgm/bgm010");
      CHECK(events[0].cueName.empty());
    }
    CHECK(controller.takeEvents().empty());
  }
  {
    // One quantum of fade: gain = 64 / 4800, output = 0.5 * gain.
    const std::vector<float> out = renderBlock(controller);
    CHECK_EQ_INT(controller.frameClock(), 64);
    CHECK_EQ_INT(controller.stats().framesRendered, 64);
    CHECK_NEAR(controller.bgmStatus(BgmSlot::A).currentGain, 64.0 / 4800.0, 1e-6);
    CHECK(controller.bgmStatus(BgmSlot::A).state == BgmSlotState::FadingIn);
    CHECK_NEAR(out.front(), 0.5 * 64.0 / 4800.0, 1e-6);
    CHECK_NEAR(out.back(), 0.5 * 64.0 / 4800.0, 1e-6);
  }
  renderBlocks(controller, 29); // total 30 quanta = 1920 frames (40 ms)
  CHECK_EQ_INT(controller.frameClock(), 1920);
  CHECK_NEAR(controller.bgmStatus(BgmSlot::A).currentGain, 0.4, 1e-6);
  CHECK(controller.bgmStatus(BgmSlot::A).state == BgmSlotState::FadingIn);
  {
    const std::vector<float> out = renderBlock(controller); // 31st quantum
    CHECK_NEAR(out.front(), 0.5 * (31.0 * 64.0 / 4800.0), 1e-6);
  }
  renderBlocks(controller, 43); // total 74 quanta = 4736 frames
  CHECK_EQ_INT(controller.frameClock(), 4736);
  CHECK_NEAR(controller.bgmStatus(BgmSlot::A).currentGain, 4736.0 / 4800.0, 1e-6);
  CHECK(controller.bgmStatus(BgmSlot::A).state == BgmSlotState::FadingIn);
  {
    const std::vector<float> out = renderBlock(controller); // 75th quantum completes fade
    CHECK_EQ_INT(controller.frameClock(), 4800);
    CHECK(controller.bgmStatus(BgmSlot::A).state == BgmSlotState::Playing);
    CHECK_NEAR(controller.bgmStatus(BgmSlot::A).currentGain, 1.0, 0.0);
    CHECK_NEAR(out.front(), 0.5, 1e-6);
    CHECK_NEAR(out.back(), 0.5, 1e-6);
  }
  CHECK(controller.takeEvents().empty());

  // --- Auto slot selection picks B; previous A track crossfades out (400 ms).
  {
    PlayOptions second;
    second.fadeInMs = 0.0f;
    const PlayResult r = controller.playBgm("bgm/bgm070", second);
    CHECK(r.ok());
    CHECK(r.slot == BgmSlot::B);
    CHECK(r.resolvedAssetId == "bgm/bgm070");
    CHECK_EQ_INT(controller.stats().bgmStarted, 2);
    CHECK_EQ_INT(controller.activeBgmCount(), 1);
    CHECK_EQ_INT(provider.streamOpens("bgm/bgm070"), 1);
    const BgmSlotStatus statusA = controller.bgmStatus(BgmSlot::A);
    CHECK(statusA.state == BgmSlotState::Idle);
    CHECK(statusA.hasOutgoing);
    const BgmSlotStatus statusB = controller.bgmStatus(BgmSlot::B);
    CHECK(statusB.state == BgmSlotState::Playing);
    CHECK_NEAR(statusB.currentGain, 1.0, 0.0);
    CHECK(!statusB.hasOutgoing);
    CHECK(statusB.assetId == "bgm/bgm070");
    CHECK(statusB.playbackId == r.playbackId);
    const std::vector<CueEvent> started = controller.takeEvents();
    CHECK_EQ_INT(started.size(), 1);
    if (started.size() == 1) {
      CHECK(started[0].type == CueEventType::BgmStarted);
      CHECK(started[0].slot == BgmSlot::B);
      CHECK(started[0].assetId == "bgm/bgm070");
    }
    // A outgoing gain = 1 - 64/19200; B = 1.0. Output = 0.5*A + 0.25*B.
    const std::vector<float> out = renderBlock(controller);
    CHECK_NEAR(out.front(), 0.5 * (1.0 - 64.0 / 19200.0) + 0.25, 1e-5);
    CHECK_NEAR(out.back(), 0.5 * (1.0 - 64.0 / 19200.0) + 0.25, 1e-5);
  }
  renderBlocks(controller, 74); // 75 quanta total into crossfade (4800 frames)
  CHECK_EQ_INT(controller.frameClock(), 4800 + 75 * 64);
  CHECK(controller.bgmStatus(BgmSlot::A).hasOutgoing);
  {
    const std::vector<float> out = renderBlock(controller);
    CHECK_NEAR(out.front(), 0.5 * (1.0 - 76.0 * 64.0 / 19200.0) + 0.25, 1e-5);
  }
  renderBlocks(controller, 74); // 150 quanta = 9600 frames (crossfade midpoint)
  CHECK(controller.bgmStatus(BgmSlot::A).hasOutgoing);
  {
    const std::vector<float> out = renderBlock(controller); // 151st quantum
    CHECK_NEAR(out.front(), 0.5 * (1.0 - 151.0 * 64.0 / 19200.0) + 0.25, 1e-5);
  }
  renderBlocks(controller, 148); // 299 quanta = 19136 frames
  CHECK(controller.bgmStatus(BgmSlot::A).hasOutgoing);
  CHECK(controller.takeEvents().empty());
  {
    const std::vector<float> out = renderBlock(controller); // 300th quantum completes fade
    CHECK_NEAR(out.front(), 0.25, 1e-6);
    CHECK(controller.bgmStatus(BgmSlot::A).state == BgmSlotState::Idle);
    CHECK(!controller.bgmStatus(BgmSlot::A).hasOutgoing);
    CHECK(controller.bgmStatus(BgmSlot::B).state == BgmSlotState::Playing);
    CHECK_EQ_INT(controller.activeBgmCount(), 1);
    CHECK_EQ_INT(controller.mixer().activeVoiceCount(), 1);
    const std::vector<CueEvent> stopped = controller.takeEvents();
    CHECK_EQ_INT(stopped.size(), 1);
    if (stopped.size() == 1) {
      CHECK(stopped[0].type == CueEventType::BgmStopped);
      CHECK(stopped[0].playbackId == first.playbackId);
      CHECK(stopped[0].slot == BgmSlot::A);
      CHECK(stopped[0].assetId == "bgm/bgm010");
    }
    CHECK_EQ_INT(controller.stats().bgmStopped, 1);
    CHECK_EQ_INT(controller.stats().bgmFinished, 0);
  }

  // --- Third Auto play picks slot A; B crossfades out with a custom 100 ms fade.
  {
    PlayOptions third;
    third.fadeInMs = 0.0f;
    third.fadeOutMs = 100.0f; // 4800 frames
    const PlayResult r = controller.playBgm("bgm/bgm210", third);
    CHECK(r.ok());
    CHECK(r.slot == BgmSlot::A);
    CHECK(controller.bgmStatus(BgmSlot::A).state == BgmSlotState::Playing);
    CHECK_NEAR(controller.bgmStatus(BgmSlot::A).currentGain, 1.0, 0.0);
    CHECK(controller.bgmStatus(BgmSlot::B).hasOutgoing);
    CHECK_EQ_INT(controller.activeBgmCount(), 1);
    const std::vector<CueEvent> events = controller.takeEvents();
    CHECK_EQ_INT(events.size(), 1);
    if (events.size() == 1) {
      CHECK(events[0].type == CueEventType::BgmStarted);
      CHECK(events[0].slot == BgmSlot::A);
      CHECK(events[0].assetId == "bgm/bgm210");
    }
    const std::vector<float> out = renderBlock(controller);
    CHECK_NEAR(out.front(), 0.25 * (1.0 - 64.0 / 4800.0) + 0.4, 1e-5);
  }
  renderBlocks(controller, 74); // 75 quanta = 4800 frames completed
  {
    const std::vector<float> out = renderBlock(controller);
    CHECK_NEAR(out.front(), 0.4, 1e-6);
    CHECK(!controller.bgmStatus(BgmSlot::B).hasOutgoing);
    CHECK(controller.bgmStatus(BgmSlot::A).state == BgmSlotState::Playing);
    const std::vector<CueEvent> events = controller.takeEvents();
    CHECK_EQ_INT(events.size(), 1);
    if (events.size() == 1) {
      CHECK(events[0].type == CueEventType::BgmStopped);
      CHECK(events[0].slot == BgmSlot::B);
      CHECK(events[0].assetId == "bgm/bgm070");
    }
    CHECK_EQ_INT(controller.stats().bgmStopped, 2);
  }

  // --- Explicit same-slot replacement (slot A): old track becomes outgoing.
  {
    PlayOptions same;
    same.slot = BgmSlot::A;
    same.fadeInMs = 0.0f;
    same.fadeOutMs = 10.0f; // 480 frames
    const PlayResult r = controller.playBgm("bgm/bgm010", same);
    CHECK(r.ok());
    CHECK(r.slot == BgmSlot::A);
    const BgmSlotStatus status = controller.bgmStatus(BgmSlot::A);
    CHECK(status.state == BgmSlotState::Playing);
    CHECK_NEAR(status.currentGain, 1.0, 0.0);
    CHECK(status.hasOutgoing);
    CHECK(status.assetId == "bgm/bgm010");
    CHECK_EQ_INT(controller.activeBgmCount(), 1);
    CHECK_EQ_INT(controller.stats().bgmStarted, 4);
    controller.takeEvents();
    const std::vector<float> out = renderBlock(controller);
    CHECK_NEAR(out.front(), 0.4 * (1.0 - 64.0 / 480.0) + 0.5, 1e-5);
  }
  renderBlocks(controller, 6); // 7 quanta = 448 frames, outgoing still fading
  CHECK(controller.bgmStatus(BgmSlot::A).hasOutgoing);
  {
    const std::vector<float> out = renderBlock(controller); // 8th quantum finishes
    CHECK_NEAR(out.front(), 0.5, 1e-6);
    CHECK(!controller.bgmStatus(BgmSlot::A).hasOutgoing);
    const std::vector<CueEvent> events = controller.takeEvents();
    CHECK_EQ_INT(events.size(), 1);
    if (events.size() == 1) {
      CHECK(events[0].type == CueEventType::BgmStopped);
      CHECK(events[0].slot == BgmSlot::A);
      CHECK(events[0].assetId == "bgm/bgm210");
    }
    CHECK_EQ_INT(controller.stats().bgmStopped, 3);
  }

  // --- crossfade=false cuts the old track immediately.
  {
    PlayOptions cut;
    cut.slot = BgmSlot::A;
    cut.fadeInMs = 0.0f;
    cut.crossfade = false;
    const PlayResult r = controller.playBgm("bgm/bgm070", cut);
    CHECK(r.ok());
    CHECK(r.slot == BgmSlot::A);
    CHECK(!controller.bgmStatus(BgmSlot::A).hasOutgoing);
    const std::vector<CueEvent> events = controller.takeEvents();
    CHECK_EQ_INT(events.size(), 2);
    if (events.size() == 2) {
      CHECK(events[0].type == CueEventType::BgmStopped);
      CHECK(events[0].slot == BgmSlot::A);
      CHECK(events[0].assetId == "bgm/bgm010");
      CHECK(events[1].type == CueEventType::BgmStarted);
      CHECK(events[1].slot == BgmSlot::A);
      CHECK(events[1].assetId == "bgm/bgm070");
      CHECK(events[1].playbackId == r.playbackId);
    }
    CHECK_EQ_INT(controller.stats().bgmStopped, 4);
    const std::vector<float> out = renderBlock(controller);
    CHECK_NEAR(out.front(), 0.25, 1e-6);
  }

  // --- Explicit slot B with crossfade=false stops A and plays B.
  {
    PlayOptions forceB;
    forceB.slot = BgmSlot::B;
    forceB.fadeInMs = 0.0f;
    forceB.crossfade = false;
    const PlayResult r = controller.playBgm("bgm/bgm010", forceB);
    CHECK(r.ok());
    CHECK(r.slot == BgmSlot::B);
    CHECK(controller.bgmStatus(BgmSlot::A).state == BgmSlotState::Idle);
    CHECK(!controller.bgmStatus(BgmSlot::A).hasOutgoing);
    CHECK(controller.bgmStatus(BgmSlot::B).state == BgmSlotState::Playing);
    CHECK_EQ_INT(controller.activeBgmCount(), 1);
    const std::vector<CueEvent> events = controller.takeEvents();
    CHECK_EQ_INT(events.size(), 2);
    if (events.size() == 2) {
      CHECK(events[0].type == CueEventType::BgmStopped);
      CHECK(events[0].slot == BgmSlot::A);
      CHECK(events[1].type == CueEventType::BgmStarted);
      CHECK(events[1].slot == BgmSlot::B);
    }
    const std::vector<float> out = renderBlock(controller);
    CHECK_NEAR(out.front(), 0.5, 1e-6);
  }

  // --- Pause/resume mutes output and freezes fade progression.
  {
    CHECK(controller.setBgmPaused(BgmSlot::B, true));
    CHECK(controller.setBgmPaused(BgmSlot::B, true));
    CHECK(!controller.setBgmPaused(BgmSlot::A, true));
    CHECK(!controller.setBgmPaused(BgmSlot::Auto, true));
    const BgmSlotStatus paused = controller.bgmStatus(BgmSlot::B);
    CHECK(paused.state == BgmSlotState::Paused);
    CHECK(paused.paused);
    CHECK_NEAR(paused.currentGain, 0.0, 0.0);
    CHECK_NEAR(controller.mixer().busVolume(BusId::BGM), 1.0, 0.0);
    const uint64_t clockBefore = controller.frameClock();
    const std::vector<float> silent = renderBlock(controller);
    CHECK(allZero(silent));
    CHECK_EQ_INT(controller.frameClock(), clockBefore + 64);
    CHECK(controller.bgmStatus(BgmSlot::B).state == BgmSlotState::Paused);
    CHECK(controller.setBgmPaused(BgmSlot::B, false));
    const BgmSlotStatus resumed = controller.bgmStatus(BgmSlot::B);
    CHECK(resumed.state == BgmSlotState::Playing);
    CHECK(!resumed.paused);
    CHECK_NEAR(resumed.currentGain, 1.0, 0.0);
    const std::vector<float> out = renderBlock(controller);
    CHECK_NEAR(out.front(), 0.5, 1e-6);
  }

  // Pause during fade-in keeps the envelope frozen; resume continues from it.
  controller.stopAllBgm(0.0f);
  controller.takeEvents();
  {
    const PlayResult r = controller.playBgm("bgm/bgm010", play);
    CHECK(r.ok());
    CHECK(controller.bgmStatus(BgmSlot::A).state == BgmSlotState::FadingIn);
    renderBlocks(controller, 10); // 640 frames
    CHECK_NEAR(controller.bgmStatus(BgmSlot::A).currentGain, 640.0 / 4800.0, 1e-6);
    CHECK(controller.setBgmPaused(BgmSlot::A, true));
    CHECK(controller.bgmStatus(BgmSlot::A).state == BgmSlotState::Paused);
    CHECK_NEAR(controller.bgmStatus(BgmSlot::A).currentGain, 0.0, 0.0);
    renderBlocks(controller, 10);
    CHECK(controller.bgmStatus(BgmSlot::A).state == BgmSlotState::Paused);
    CHECK_NEAR(controller.bgmStatus(BgmSlot::A).currentGain, 0.0, 0.0);
    CHECK(controller.setBgmPaused(BgmSlot::A, false));
    CHECK(controller.bgmStatus(BgmSlot::A).state == BgmSlotState::FadingIn);
    CHECK_NEAR(controller.bgmStatus(BgmSlot::A).currentGain, 640.0 / 4800.0, 1e-6);
    const std::vector<float> out = renderBlock(controller); // resumes at quantum 11
    CHECK_NEAR(out.front(), 0.5 * (11.0 * 64.0 / 4800.0), 1e-6);
    CHECK_NEAR(controller.bgmStatus(BgmSlot::A).currentGain, 11.0 * 64.0 / 4800.0, 1e-6);
  }
  controller.stopAllBgm(0.0f);
}

// ---------------------------------------------------------------------------
// Tests: BGM loop/once finish, stopBgm / stopAllBgm (immediate and faded)
// ---------------------------------------------------------------------------

void testBgmLoopOnceAndStops() {
  CHECK(gManifestLoaded);
  MemoryCueAssetProvider provider;
  putConstStream(provider, "bgm/bgm010", 300, 0.2f);
  putConstStream(provider, "bgm/bgm210", 300, 0.4f);
  putConstStream(provider, "bgm/bgm070", 1000, 0.25f);
  putConstStream(provider, "bgm/bgm150_2", 1000, 0.25f);
  CueController controller;
  CHECK(initController(controller, &provider));
  PlayOptions opts;
  opts.fadeInMs = 0.0f;

  // SC_bgm010_Once in Auto mode does not loop: 300-frame clip finishes naturally.
  const PlayResult once = controller.playBgm("SC_bgm010_Once", opts);
  CHECK(once.ok());
  CHECK(once.slot == BgmSlot::A);
  CHECK(controller.bgmStatus(BgmSlot::A).once);
  CHECK(controller.bgmStatus(BgmSlot::A).state == BgmSlotState::Playing);
  CHECK_EQ_INT(controller.stats().bgmStarted, 1);
  {
    const std::vector<CueEvent> events = controller.takeEvents();
    CHECK_EQ_INT(events.size(), 1);
    if (events.size() == 1) {
      CHECK(events[0].type == CueEventType::BgmStarted);
      CHECK(events[0].cueName == "SC_bgm010_Once");
    }
  }
  renderBlocks(controller, 5); // 320 frames rendered, clip ends during block 5
  CHECK_EQ_INT(controller.frameClock(), 320);
  CHECK(controller.bgmStatus(BgmSlot::A).state == BgmSlotState::Playing);
  CHECK_EQ_INT(controller.activeBgmCount(), 1);
  CHECK(controller.takeEvents().empty());
  {
    const std::vector<float> out = renderBlock(controller); // boundary at 320 polls finish
    CHECK(allZero(out));
    CHECK_EQ_INT(controller.frameClock(), 384);
    CHECK(controller.bgmStatus(BgmSlot::A).state == BgmSlotState::Idle);
    CHECK_EQ_INT(controller.activeBgmCount(), 0);
    CHECK_EQ_INT(controller.mixer().activeVoiceCount(), 0);
    const std::vector<CueEvent> events = controller.takeEvents();
    CHECK_EQ_INT(events.size(), 1);
    if (events.size() == 1) {
      CHECK(events[0].type == CueEventType::BgmFinished);
      CHECK(events[0].playbackId == once.playbackId);
      CHECK_EQ_INT(events[0].frame, 320);
      CHECK(events[0].slot == BgmSlot::A);
      CHECK(events[0].assetId == "bgm/bgm010");
      CHECK(events[0].cueName == "SC_bgm010_Once");
    }
    CHECK_EQ_INT(controller.stats().bgmFinished, 1);
    CHECK_EQ_INT(controller.stats().bgmStopped, 0);
  }

  // ForceLoop overrides the once wrapper and loops the 300-frame clip.
  opts.loop = LoopMode::ForceLoop;
  const PlayResult looped = controller.playBgm("SC_bgm210_Once", opts);
  CHECK(looped.ok());
  CHECK(looped.slot == BgmSlot::A);
  CHECK(!controller.bgmStatus(BgmSlot::A).once);
  controller.takeEvents();
  renderBlocks(controller, 20); // 1280 frames > 300-frame clip (loops ~4x)
  CHECK(controller.bgmStatus(BgmSlot::A).state == BgmSlotState::Playing);
  CHECK_EQ_INT(controller.activeBgmCount(), 1);
  CHECK_EQ_INT(controller.stats().bgmFinished, 1);
  {
    const std::vector<float> out = renderBlock(controller);
    for (float sample : out) {
      CHECK_NEAR(sample, 0.4, 1e-6);
    }
  }
  controller.stopAllBgm(0.0f);
  controller.takeEvents();

  // Default looping BGM asset keeps playing past the end of its clip.
  const PlayResult bgm = controller.playBgm("bgm/bgm150_2", opts);
  CHECK(bgm.ok());
  CHECK(!controller.bgmStatus(BgmSlot::A).once);
  controller.takeEvents();
  renderBlocks(controller, 40); // 2560 frames > 1000-frame clip
  CHECK(controller.bgmStatus(BgmSlot::A).state == BgmSlotState::Playing);
  CHECK_EQ_INT(controller.stats().bgmFinished, 1);
  {
    const std::vector<float> out = renderBlock(controller);
    for (float sample : out) {
      CHECK_NEAR(sample, 0.25, 1e-6);
    }
  }

  // stopBgm default fade (400 ms = 19200 frames = 300 quanta).
  const uint64_t stopStart = controller.frameClock();
  {
    CHECK(controller.stopBgm(BgmSlot::A));
    CHECK(controller.bgmStatus(BgmSlot::A).state == BgmSlotState::FadingOut);
    CHECK(!controller.stopBgm(BgmSlot::A)); // already stopping
    CHECK(!controller.stopBgm(BgmSlot::B)); // idle slot
    CHECK_EQ_INT(controller.activeBgmCount(), 1);
    const std::vector<float> out = renderBlock(controller);
    CHECK_NEAR(out.front(), 0.25 * (1.0 - 64.0 / 19200.0), 1e-6);
  }
  renderBlocks(controller, 298); // quanta 2..299
  CHECK(controller.bgmStatus(BgmSlot::A).state == BgmSlotState::FadingOut);
  CHECK(controller.takeEvents().empty());
  {
    const std::vector<float> out = renderBlock(controller); // quantum 300 completes
    CHECK(allZero(out));
    CHECK(controller.bgmStatus(BgmSlot::A).state == BgmSlotState::Idle);
    CHECK_EQ_INT(controller.activeBgmCount(), 0);
    const std::vector<CueEvent> events = controller.takeEvents();
    CHECK_EQ_INT(events.size(), 1);
    if (events.size() == 1) {
      CHECK(events[0].type == CueEventType::BgmStopped);
      CHECK(events[0].playbackId == bgm.playbackId);
      CHECK_EQ_INT(events[0].frame, stopStart + 299ULL * 64ULL);
      CHECK(events[0].slot == BgmSlot::A);
      CHECK(events[0].assetId == "bgm/bgm150_2");
    }
    CHECK_EQ_INT(controller.stats().bgmStopped, 2); // 1 from stopAllBgm + this
  }

  // Immediate stop emits BgmStopped at the current frame.
  {
    const PlayResult r = controller.playBgm("bgm/bgm150_2", opts);
    CHECK(r.ok());
    controller.takeEvents();
    const uint64_t at = controller.frameClock();
    CHECK(controller.stopBgm(BgmSlot::A, 0.0f));
    CHECK(controller.bgmStatus(BgmSlot::A).state == BgmSlotState::Idle);
    CHECK_EQ_INT(controller.activeBgmCount(), 0);
    const std::vector<CueEvent> events = controller.takeEvents();
    CHECK_EQ_INT(events.size(), 1);
    if (events.size() == 1) {
      CHECK(events[0].type == CueEventType::BgmStopped);
      CHECK(events[0].playbackId == r.playbackId);
      CHECK_EQ_INT(events[0].frame, at);
    }
    CHECK(!controller.stopBgm(BgmSlot::A, 0.0f));
  }

  // stopAllBgm(0) cuts current tracks and outgoing crossfade tracks.
  {
    const PlayResult a = controller.playBgm("bgm/bgm010", opts);
    CHECK(a.ok());
    const PlayResult b = controller.playBgm("bgm/bgm070", opts);
    CHECK(b.ok());
    CHECK(b.slot == BgmSlot::B);
    CHECK(controller.bgmStatus(BgmSlot::A).hasOutgoing);
    controller.takeEvents();
    controller.stopAllBgm(0.0f);
    CHECK_EQ_INT(controller.activeBgmCount(), 0);
    CHECK(!controller.bgmStatus(BgmSlot::A).hasOutgoing);
    CHECK(!controller.bgmStatus(BgmSlot::B).hasOutgoing);
    CHECK_EQ_INT(controller.mixer().activeVoiceCount(), 0);
    const std::vector<CueEvent> events = controller.takeEvents();
    CHECK_EQ_INT(events.size(), 2);
    if (events.size() == 2) {
      CHECK(events[0].type == CueEventType::BgmStopped);
      CHECK(events[0].playbackId == b.playbackId);
      CHECK(events[0].slot == BgmSlot::B);
      CHECK(events[1].type == CueEventType::BgmStopped);
      CHECK(events[1].playbackId == a.playbackId);
      CHECK(events[1].slot == BgmSlot::A);
    }
  }

  // stopAllBgm(fade) fades current tracks; outgoing crossfade finishes on its own.
  {
    const PlayResult a = controller.playBgm("bgm/bgm150_2", opts);
    CHECK(a.ok());
    const PlayResult b = controller.playBgm("bgm/bgm010", opts); // crossfade 400 ms
    CHECK(b.ok());
    CHECK(b.slot == BgmSlot::B);
    CHECK(controller.bgmStatus(BgmSlot::A).hasOutgoing);
    controller.takeEvents();
    controller.stopAllBgm(50.0f); // 2400 frames = 37.5 quanta
    CHECK(controller.bgmStatus(BgmSlot::B).state == BgmSlotState::FadingOut);
    renderBlocks(controller, 37); // 2368 frames
    CHECK(controller.bgmStatus(BgmSlot::B).state == BgmSlotState::FadingOut);
    CHECK(controller.bgmStatus(BgmSlot::A).hasOutgoing);
    CHECK(controller.takeEvents().empty());
    renderBlock(controller); // 38th quantum completes B's 2400-frame fade
    {
      const std::vector<CueEvent> events = controller.takeEvents();
      CHECK_EQ_INT(events.size(), 1);
      if (events.size() == 1) {
        CHECK(events[0].type == CueEventType::BgmStopped);
        CHECK(events[0].playbackId == b.playbackId);
        CHECK(events[0].slot == BgmSlot::B);
      }
    }
    CHECK(controller.bgmStatus(BgmSlot::B).state == BgmSlotState::Idle);
    CHECK(controller.bgmStatus(BgmSlot::A).hasOutgoing);
    renderBlocks(controller, 261); // total 299 quanta into A's 300-quantum fade
    CHECK(controller.bgmStatus(BgmSlot::A).hasOutgoing);
    CHECK(controller.takeEvents().empty());
    renderBlock(controller); // 300th quantum completes A's crossfade-out
    {
      const std::vector<CueEvent> events = controller.takeEvents();
      CHECK_EQ_INT(events.size(), 1);
      if (events.size() == 1) {
        CHECK(events[0].type == CueEventType::BgmStopped);
        CHECK(events[0].playbackId == a.playbackId);
        CHECK(events[0].slot == BgmSlot::A);
      }
    }
    CHECK(!controller.bgmStatus(BgmSlot::A).hasOutgoing);
    CHECK_EQ_INT(controller.activeBgmCount(), 0);
    CHECK_EQ_INT(controller.mixer().activeVoiceCount(), 0);
  }
}

// ---------------------------------------------------------------------------
// Tests: block-split invariance, renderInt16 equivalence, WAV backend callback
// ---------------------------------------------------------------------------

struct ScriptResult {
  std::vector<float> floats;
  std::vector<int16_t> int16s;
  std::vector<CueEvent> events;
  CueControllerStats stats;
  uint64_t frameClock = 0;
  BgmSlotStatus slotA;
  BgmSlotStatus slotB;
  size_t activeSe = 0;
  size_t activeVoice = 0;
};

void registerScriptClips(MemoryCueAssetProvider& provider) {
  putConstStream(provider, "bgm/bgm010", 2000, 0.3f, 37);
  putConstStream(provider, "bgm/bgm070", 2000, 0.2f, 53);
  putConstClip(provider, "se/PutGlass", 3500, 0.2f);
  putConstClip(provider, "voice/EVE_000_000", 4500, 0.15f);
}

bool statsEqual(const CueControllerStats& a, const CueControllerStats& b) {
  return a.bgmStarted == b.bgmStarted && a.bgmFinished == b.bgmFinished &&
         a.bgmStopped == b.bgmStopped && a.seStarted == b.seStarted &&
         a.seFinished == b.seFinished && a.seStopped == b.seStopped &&
         a.seStolen == b.seStolen && a.voiceStarted == b.voiceStarted &&
         a.voiceQueued == b.voiceQueued && a.voiceFinished == b.voiceFinished &&
         a.voiceStopped == b.voiceStopped && a.voiceRejected == b.voiceRejected &&
         a.randomSelections == b.randomSelections && a.missingAssets == b.missingAssets &&
         a.poolFullRejects == b.poolFullRejects && a.perCueRejects == b.perCueRejects &&
         a.framesRendered == b.framesRendered;
}

bool eventsEqual(const std::vector<CueEvent>& a, const std::vector<CueEvent>& b) {
  if (a.size() != b.size()) {
    return false;
  }
  for (size_t i = 0; i < a.size(); ++i) {
    if (a[i].type != b[i].type || a[i].playbackId != b[i].playbackId ||
        a[i].frame != b[i].frame || a[i].slot != b[i].slot || a[i].assetId != b[i].assetId ||
        a[i].cueName != b[i].cueName) {
      return false;
    }
  }
  return true;
}

bool slotStatusEqual(const BgmSlotStatus& a, const BgmSlotStatus& b) {
  return a.state == b.state && a.playbackId == b.playbackId && a.assetId == b.assetId &&
         a.cueName == b.cueName && a.once == b.once && a.paused == b.paused &&
         a.hasOutgoing == b.hasOutgoing && a.currentGain == b.currentGain;
}

ScriptResult runCueScript(CueController& controller, bool weirdSplits, bool renderAsInt16) {
  ScriptResult result;
  const size_t pattern[] = {1, 7, 13, 64, 100, 31, 257, 3, 63, 65, 128, 2};
  const size_t patternCount = sizeof(pattern) / sizeof(pattern[0]);
  size_t chunkIndex = 0;
  const auto renderTo = [&](uint64_t target) {
    while (controller.frameClock() < target) {
      const uint64_t remaining = target - controller.frameClock();
      size_t chunk = weirdSplits ? pattern[chunkIndex++ % patternCount] : 1024;
      if (static_cast<uint64_t>(chunk) > remaining) {
        chunk = static_cast<size_t>(remaining);
      }
      if (renderAsInt16) {
        std::vector<int16_t> buffer(chunk * 2, 0);
        controller.renderInt16(buffer.data(), chunk);
        result.int16s.insert(result.int16s.end(), buffer.begin(), buffer.end());
      } else {
        std::vector<float> buffer(chunk * 2, 0.0f);
        controller.renderFloat(buffer.data(), chunk);
        result.floats.insert(result.floats.end(), buffer.begin(), buffer.end());
      }
    }
  };

  controller.setRandomSeed(99);
  const PlayResult bgm1 = controller.playBgm("bgm/bgm010"); // default 100 ms fade-in
  CHECK(bgm1.ok());
  PlayOptions se1;
  se1.volume = 0.8f;
  const PlayResult seOne = controller.playSe("se/PutGlass", se1);
  CHECK(seOne.ok());
  renderTo(1000);
  PlayOptions voiceOpts;
  voiceOpts.volume = 0.9f;
  const PlayResult voice = controller.playVoice("voice/EVE_000_000", voiceOpts);
  CHECK(voice.ok());
  renderTo(1920);
  PlayOptions crossfade;
  crossfade.fadeInMs = 0.0f;
  crossfade.fadeOutMs = 200.0f;
  const PlayResult bgm2 = controller.playBgm("bgm/bgm070", crossfade);
  CHECK(bgm2.ok());
  CHECK(bgm2.slot == BgmSlot::B);
  renderTo(3000);
  CHECK(controller.stopVoice(voice.playbackId, 30.0f));
  renderTo(5000);
  CHECK(controller.stopBgm(bgm2.slot, 50.0f));
  PlayOptions se2;
  se2.volume = 0.5f;
  se2.priority = 5;
  const PlayResult seTwo = controller.playSe("se/PutGlass", se2);
  CHECK(seTwo.ok());
  renderTo(8000);

  result.events = controller.takeEvents();
  result.stats = controller.stats();
  result.frameClock = controller.frameClock();
  result.slotA = controller.bgmStatus(BgmSlot::A);
  result.slotB = controller.bgmStatus(BgmSlot::B);
  result.activeSe = controller.activeSeCount();
  result.activeVoice = controller.activeVoiceCount();
  return result;
}

void testBlockSplitInvarianceAndInt16() {
  CHECK(gManifestLoaded);
  MemoryCueAssetProvider providerCoarse;
  MemoryCueAssetProvider providerWeird;
  registerScriptClips(providerCoarse);
  registerScriptClips(providerWeird);

  CueController coarse;
  CHECK(initController(coarse, &providerCoarse));
  const ScriptResult coarseResult = runCueScript(coarse, false, false);

  CueController weird;
  CHECK(initController(weird, &providerWeird));
  const ScriptResult weirdResult = runCueScript(weird, true, false);

  CHECK_EQ_INT(coarseResult.floats.size(), 8000u * 2u);
  CHECK_EQ_INT(weirdResult.floats.size(), 8000u * 2u);
  CHECK_EQ_INT(coarseResult.frameClock, 8000);
  CHECK_EQ_INT(weirdResult.frameClock, 8000);
  CHECK(coarseResult.floats == weirdResult.floats);
  CHECK(std::memcmp(coarseResult.floats.data(), weirdResult.floats.data(),
                    coarseResult.floats.size() * sizeof(float)) == 0);
  CHECK(!allZero(weirdResult.floats));
  CHECK(eventsEqual(coarseResult.events, weirdResult.events));
  CHECK(statsEqual(coarseResult.stats, weirdResult.stats));
  CHECK(slotStatusEqual(coarseResult.slotA, weirdResult.slotA));
  CHECK(slotStatusEqual(coarseResult.slotB, weirdResult.slotB));
  CHECK_EQ_INT(coarseResult.activeSe, weirdResult.activeSe);
  CHECK_EQ_INT(coarseResult.activeVoice, weirdResult.activeVoice);

  // Sanity-check the script's state outcomes (also verifies identical end state).
  CHECK(coarseResult.slotA.hasOutgoing); // 200 ms crossfade-out still running at 8000
  CHECK(coarseResult.slotB.state == BgmSlotState::Idle ||
        coarseResult.slotB.state == BgmSlotState::Playing);
  CHECK_EQ_INT(coarseResult.stats.bgmStarted, 2);
  CHECK_EQ_INT(coarseResult.stats.seStarted, 2);
  CHECK_EQ_INT(coarseResult.stats.voiceStarted, 1);
  CHECK_EQ_INT(coarseResult.stats.voiceStopped, 1);
  CHECK_EQ_INT(weird.activeSeCount(), 1); // se2 (5000..8500) still playing
  CHECK_EQ_INT(weird.activeVoiceCount(), 0);
  CHECK(!weird.voicePrimaryActive());
  CHECK(weird.bgmStatus(BgmSlot::A).hasOutgoing);

  // renderInt16() is bit-identical to convertFloatToPcm16(renderFloat()).
  MemoryCueAssetProvider providerFloat;
  MemoryCueAssetProvider providerInt16;
  registerScriptClips(providerFloat);
  registerScriptClips(providerInt16);
  CueController floatController;
  CHECK(initController(floatController, &providerFloat));
  const ScriptResult floatResult = runCueScript(floatController, true, false);
  CueController int16Controller;
  CHECK(initController(int16Controller, &providerInt16));
  const ScriptResult int16Result = runCueScript(int16Controller, true, true);

  CHECK(floatResult.int16s.empty());
  CHECK(int16Result.floats.empty());
  CHECK_EQ_INT(int16Result.int16s.size(), 8000u * 2u);
  std::vector<int16_t> converted(floatResult.floats.size(), 0);
  convertFloatToPcm16(floatResult.floats.data(), converted.data(), converted.size());
  CHECK(converted == int16Result.int16s);
  int16_t peak = 0;
  for (int16_t sample : int16Result.int16s) {
    const int magnitude = sample < 0 ? -static_cast<int>(sample) : static_cast<int>(sample);
    if (magnitude > peak) {
      peak = static_cast<int16_t>(magnitude);
    }
  }
  CHECK(peak > 1000);
  CHECK(eventsEqual(floatResult.events, int16Result.events));
  CHECK(statsEqual(floatResult.stats, int16Result.stats));
}

void testRenderCallbackAndWavBackend() {
  CHECK(gManifestLoaded);
  MemoryCueAssetProvider provider;
  putConstStream(provider, "bgm/bgm010", 48000, 0.3f, 64);
  CueController controller;
  CHECK(initController(controller, &provider));
  PlayOptions opts;
  opts.fadeInMs = 0.0f;
  CHECK(controller.playBgm("bgm/bgm010", opts).ok());
  controller.takeEvents();

  // Direct callback guards: null user or null buffer are harmless.
  {
    float buffer[4] = {9.0f, 9.0f, 9.0f, 9.0f};
    CueController::renderCallback(nullptr, buffer, 2);
    for (float sample : buffer) {
      CHECK_NEAR(sample, 0.0, 0.0);
    }
    float guard[4] = {7.0f, 7.0f, 7.0f, 7.0f};
    CueController::renderCallback(&controller, nullptr, 2);
    CueController::renderCallback(&controller, guard, 0);
    for (float sample : guard) {
      CHECK_NEAR(sample, 7.0, 0.0);
    }
    CHECK_EQ_INT(controller.frameClock(), 0);

    CueController unloaded;
    float unloadedBuffer[6] = {5.0f, 5.0f, 5.0f, 5.0f, 5.0f, 5.0f};
    CueController::renderCallback(&unloaded, unloadedBuffer, 3);
    for (float sample : unloadedBuffer) {
      CHECK_NEAR(sample, 0.0, 0.0);
    }
  }

  // Offline WAV backend using CueController::renderCallback as the sink.
  WavFileBackendConfig config;
  config.path = joinPath("cue_controller_reference_int16.wav");
  config.format = SampleFormat::Int16;
  config.spec = AudioSpec{kMixSampleRate, kMixChannels};
  config.blockFrames = 128;
  WavFileBackend backend(config);
  std::string error;
  CHECK(backend.open(config.spec, &CueController::renderCallback, &controller, &error));
  CHECK(error.empty());
  CHECK(backend.start());
  CHECK(backend.renderOffline(512, &error));
  CHECK(error.empty());
  backend.stop();
  const AudioBackendStatus statusBeforeClose = backend.status();
  CHECK_EQ_INT(statusBeforeClose.callbacks, 4);
  CHECK_EQ_INT(statusBeforeClose.framesRendered, 512);
  CHECK_EQ_INT(statusBeforeClose.framesOutput, 512);
  CHECK_EQ_INT(statusBeforeClose.errors, 0);
  CHECK(!statusBeforeClose.running);
  backend.close();
  CHECK_EQ_INT(controller.frameClock(), 512);
  CHECK_EQ_INT(controller.stats().framesRendered, 512);
  CHECK_NEAR(controller.bgmStatus(BgmSlot::A).currentGain, 1.0, 0.0);

  WavData wav;
  CHECK(readWavFile(config.path, wav, &error));
  CHECK_EQ_INT(wav.sampleRate, 48000);
  CHECK_EQ_INT(wav.channels, 2);
  CHECK(wav.sourceFormat == SampleFormat::Int16);
  CHECK_EQ_INT(wav.frameCount, 512);
  CHECK_EQ_INT(wav.samples.size(), 1024);
  for (float sample : wav.samples) {
    CHECK_NEAR(sample, 0.3, 5e-5);
  }
  // PCM16 quantization of 0.3 is lround(0.3 * 32767) = 9830.
  if (!wav.samples.empty()) {
    CHECK_NEAR(wav.samples[0], 9830.0 / 32767.0, 1e-6);
  }
}

// ---------------------------------------------------------------------------
// Tests: SE pool natural finish, stopSe (immediate/fade), stopAllSe
// ---------------------------------------------------------------------------

void testSeLifecycleAndStops() {
  CHECK(gManifestLoaded);
  MemoryCueAssetProvider provider;
  putConstClip(provider, "se/PutGlass", 480, 0.4f); // 10 ms clip
  putConstClip(provider, "se/Kiss", 4800, 0.2f);
  putConstClip(provider, "se/ArtNext", 48000, 0.1f);
  putConstClip(provider, "se/Drinking", 48000, 0.1f);
  CueController controller;
  CHECK(initController(controller, &provider));
  CHECK_EQ_INT(controller.sePoolCapacity(), 16);
  CHECK_EQ_INT(controller.sePoolMaxPerCue(), 4);

  // --- Natural finish of a 480-frame one-shot.
  const PlayResult glass = controller.playSe("se/PutGlass");
  CHECK(glass.ok());
  CHECK(glass.resolvedAssetId == "se/PutGlass");
  CHECK(glass.resolvedCueName.empty());
  CHECK(glass.playbackId != 0);
  CHECK(glass.mixerVoice != kInvalidVoiceHandle);
  CHECK_EQ_INT(provider.clipLoads("se/PutGlass"), 1);
  CHECK_EQ_INT(controller.activeSeCount(), 1);
  CHECK_EQ_INT(controller.mixer().activeVoiceCount(), 1);
  CHECK_EQ_INT(controller.stats().seStarted, 1);
  {
    const std::vector<CueEvent> events = controller.takeEvents();
    CHECK_EQ_INT(events.size(), 1);
    if (events.size() == 1) {
      CHECK(events[0].type == CueEventType::SeStarted);
      CHECK(events[0].playbackId == glass.playbackId);
      CHECK_EQ_INT(events[0].frame, 0);
      CHECK(events[0].slot == BgmSlot::Auto);
      CHECK(events[0].assetId == "se/PutGlass");
      CHECK(events[0].cueName.empty());
    }
  }
  renderBlocks(controller, 7); // 448 frames: 32 frames remain
  CHECK_EQ_INT(controller.frameClock(), 448);
  CHECK_EQ_INT(controller.activeSeCount(), 1);
  CHECK_EQ_INT(controller.stats().seFinished, 0);
  renderBlocks(controller, 1); // block 8 renders clip frames 448..479 + silence
  CHECK_EQ_INT(controller.frameClock(), 512);
  CHECK_EQ_INT(controller.activeSeCount(), 1); // finish polled at next boundary
  CHECK(controller.takeEvents().empty());
  {
    const std::vector<float> out = renderBlock(controller); // boundary 512 polls finish
    CHECK_EQ_INT(controller.frameClock(), 576);
    CHECK(allZero(out));
    CHECK_EQ_INT(controller.activeSeCount(), 0);
    CHECK_EQ_INT(controller.mixer().activeVoiceCount(), 0);
    CHECK_EQ_INT(controller.stats().seFinished, 1);
    CHECK_EQ_INT(controller.stats().seStopped, 0);
    const std::vector<CueEvent> events = controller.takeEvents();
    CHECK_EQ_INT(events.size(), 1);
    if (events.size() == 1) {
      CHECK(events[0].type == CueEventType::SeFinished);
      CHECK(events[0].playbackId == glass.playbackId);
      CHECK_EQ_INT(events[0].frame, 512);
      CHECK(events[0].slot == BgmSlot::Auto);
      CHECK(events[0].assetId == "se/PutGlass");
    }
  }

  // --- Immediate stop.
  {
    const PlayResult r = controller.playSe("se/Kiss");
    CHECK(r.ok());
    CHECK_EQ_INT(controller.activeSeCount(), 1);
    controller.takeEvents();
    const uint64_t at = controller.frameClock();
    CHECK(controller.stopSe(r.playbackId, 0.0f));
    CHECK(!controller.stopSe(r.playbackId, 0.0f));
    CHECK(!controller.stopSe(999999, 0.0f));
    CHECK_EQ_INT(controller.activeSeCount(), 0);
    CHECK_EQ_INT(controller.mixer().activeVoiceCount(), 0);
    const std::vector<CueEvent> events = controller.takeEvents();
    CHECK_EQ_INT(events.size(), 1);
    if (events.size() == 1) {
      CHECK(events[0].type == CueEventType::SeStopped);
      CHECK(events[0].playbackId == r.playbackId);
      CHECK_EQ_INT(events[0].frame, at);
      CHECK(events[0].assetId == "se/Kiss");
    }
    CHECK_EQ_INT(controller.stats().seStopped, 1);
    CHECK_EQ_INT(controller.stats().seFinished, 1);
  }

  // --- Fade-out stop (10 ms = 480 frames = 7.5 quanta).
  {
    const PlayResult r = controller.playSe("se/Kiss");
    CHECK(r.ok());
    controller.takeEvents();
    const uint64_t stopAt = controller.frameClock();
    CHECK(controller.stopSe(r.playbackId, 10.0f));
    CHECK(!controller.stopSe(r.playbackId, 10.0f)); // already stopping
    CHECK_EQ_INT(controller.activeSeCount(), 1);
    renderBlocks(controller, 7); // 448 frames of fade
    CHECK_EQ_INT(controller.frameClock(), stopAt + 448);
    CHECK_EQ_INT(controller.activeSeCount(), 1);
    CHECK_EQ_INT(controller.stats().seStopped, 1);
    CHECK(controller.takeEvents().empty());
    const std::vector<float> lastFadeBlock = render(controller, 0);
    CHECK(lastFadeBlock.empty());
    // Next quantum boundary (elapsed 512 >= 480) stops the voice and emits SeStopped.
    const std::vector<float> out = renderBlock(controller);
    CHECK(allZero(out));
    CHECK_EQ_INT(controller.activeSeCount(), 0);
    CHECK_EQ_INT(controller.mixer().activeVoiceCount(), 0);
    CHECK_EQ_INT(controller.stats().seStopped, 2);
    const std::vector<CueEvent> events = controller.takeEvents();
    CHECK_EQ_INT(events.size(), 1);
    if (events.size() == 1) {
      CHECK(events[0].type == CueEventType::SeStopped);
      CHECK(events[0].playbackId == r.playbackId);
      CHECK_EQ_INT(events[0].frame, stopAt + 7ULL * 64ULL);
      CHECK(events[0].assetId == "se/Kiss");
    }
  }

  // Fade-out envelope gain is applied to the mixer voice (check first quantum).
  {
    const PlayResult r = controller.playSe("se/Kiss", PlayOptions{});
    CHECK(r.ok());
    controller.takeEvents();
    const uint64_t stopAt = controller.frameClock();
    CHECK(controller.stopSe(r.playbackId, 10.0f));
    const std::vector<float> out = renderBlock(controller);
    CHECK_NEAR(out.front(), 0.2 * (1.0 - 64.0 / 480.0), 1e-6);
    CHECK_NEAR(out.back(), 0.2 * (1.0 - 64.0 / 480.0), 1e-6);
    renderBlocks(controller, 7); // completes the fade
    CHECK_EQ_INT(controller.activeSeCount(), 0);
    CHECK_EQ_INT(controller.stats().seStopped, 3);
    const std::vector<CueEvent> events = controller.takeEvents();
    CHECK_EQ_INT(events.size(), 1);
    if (events.size() == 1) {
      CHECK(events[0].type == CueEventType::SeStopped);
      CHECK_EQ_INT(events[0].frame, stopAt + 7ULL * 64ULL);
    }
  }

  // --- stopAllSe stops every active voice and emits SeStopped for each.
  {
    const PlayResult a = controller.playSe("se/ArtNext");
    const PlayResult b = controller.playSe("se/Drinking");
    CHECK(a.ok());
    CHECK(b.ok());
    CHECK_EQ_INT(controller.activeSeCount(), 2);
    controller.takeEvents();
    const uint64_t at = controller.frameClock();
    const uint64_t stoppedBefore = controller.stats().seStopped;
    controller.stopAllSe();
    CHECK_EQ_INT(controller.activeSeCount(), 0);
    CHECK_EQ_INT(controller.mixer().activeVoiceCount(), 0);
    CHECK_EQ_INT(controller.stats().seStopped, stoppedBefore + 2);
    const std::vector<CueEvent> events = controller.takeEvents();
    CHECK_EQ_INT(events.size(), 2);
    if (events.size() == 2) {
      CHECK(events[0].type == CueEventType::SeStopped);
      CHECK(events[0].playbackId == a.playbackId);
      CHECK_EQ_INT(events[0].frame, at);
      CHECK(events[0].assetId == "se/ArtNext");
      CHECK(events[1].type == CueEventType::SeStopped);
      CHECK(events[1].playbackId == b.playbackId);
      CHECK(events[1].assetId == "se/Drinking");
    }
    controller.stopAllSe(); // no-op
    CHECK(controller.takeEvents().empty());
    CHECK_EQ_INT(controller.stats().seStopped, stoppedBefore + 2);
  }
}

// ---------------------------------------------------------------------------
// Tests: SE per-cue concurrency limit, pool capacity, priority steal rule
// ---------------------------------------------------------------------------

void testSePerCueLimitAndPoolSteal() {
  CHECK(gManifestLoaded);
  MemoryCueAssetProvider provider;
  putConstClip(provider, "se/PutGlass", 48000, 0.1f);
  putConstClip(provider, "se/Kiss", 48000, 0.1f);
  putConstClip(provider, "se/ArtNext", 48000, 0.1f);
  putConstClip(provider, "se/Drinking", 48000, 0.1f);
  putConstClip(provider, "se/Blackout", 48000, 0.1f);
  putConstClip(provider, "se/Book_Open", 48000, 0.1f);
  putConstClip(provider, "se/CRIME", 48000, 0.1f);
  putConstClip(provider, "me/me001", 48000, 0.1f);
  putVariantClips(provider, "SC_MainGame_Board_Count_Down", 48000);

  CueController controller;
  CHECK(initController(controller, &provider));

  // configureSePool validation.
  CHECK(!controller.configureSePool(0, 4));
  CHECK(!controller.configureSePool(25, 4)); // > sePoolMaxSize (24)
  CHECK(!controller.configureSePool(4, 0));
  CHECK_EQ_INT(controller.sePoolCapacity(), 16);
  CHECK_EQ_INT(controller.sePoolMaxPerCue(), 4);
  CHECK(controller.configureSePool(24, 2));
  CHECK_EQ_INT(controller.sePoolCapacity(), 24);
  CHECK_EQ_INT(controller.sePoolMaxPerCue(), 2);
  CHECK(controller.configureSePool(4, 2));
  CHECK_EQ_INT(controller.sePoolCapacity(), 4);
  CHECK_EQ_INT(controller.sePoolMaxPerCue(), 2);

  // --- Per-cue limit keyed by asset ID for direct asset plays.
  {
    const PlayResult first = controller.playSe("se/PutGlass");
    CHECK(first.ok());
    const PlayResult second = controller.playSe("se/PutGlass");
    CHECK(second.ok());
    CHECK(first.playbackId != second.playbackId);
    controller.takeEvents();
    const PlayResult third = controller.playSe("se/PutGlass");
    CHECK(third.status == CueStatus::PerCueLimit);
    CHECK(!third.ok());
    CHECK_EQ_INT(third.playbackId, 0);
    CHECK(third.mixerVoice == kInvalidVoiceHandle);
    CHECK_EQ_INT(controller.activeSeCount(), 2);
    CHECK_EQ_INT(controller.stats().seStarted, 2);
    CHECK_EQ_INT(controller.stats().perCueRejects, 1);
    CHECK_EQ_INT(controller.stats().poolFullRejects, 0);
    CHECK_EQ_INT(controller.stats().seStolen, 0);
    CHECK(controller.takeEvents().empty());
    // A different asset is counted separately.
    const PlayResult other = controller.playSe("se/Kiss");
    CHECK(other.ok());
    CHECK_EQ_INT(controller.activeSeCount(), 3);
    controller.stopAllSe();
  }

  // --- Per-cue limit keyed by SC SoundCue name (variants share one limit).
  {
    PlayOptions opts;
    opts.variantIndex = 0;
    const PlayResult a = controller.playSe("SC_MainGame_Board_Count_Down", opts);
    CHECK(a.ok());
    opts.variantIndex = 1;
    const PlayResult b = controller.playSe("SC_MainGame_Board_Count_Down", opts);
    CHECK(b.ok());
    CHECK(a.resolvedAssetId == "se/Baccuhs_NumberDown_1");
    CHECK(b.resolvedAssetId == "se/Baccuhs_NumberDown_2");
    controller.takeEvents();
    opts.variantIndex = 2;
    const PlayResult c = controller.playSe("SC_MainGame_Board_Count_Down", opts);
    CHECK(c.status == CueStatus::PerCueLimit);
    CHECK_EQ_INT(controller.activeSeCount(), 2);
    CHECK_EQ_INT(controller.stats().perCueRejects, 2);
    CHECK_EQ_INT(controller.stats().seStarted, 5);
    // Direct asset play uses a different per-cue key and is still accepted.
    const PlayResult direct = controller.playSe("se/Baccuhs_NumberDown_3", opts);
    CHECK(direct.ok());
    CHECK_EQ_INT(controller.activeSeCount(), 3);
    controller.stopAllSe();
  }

  // --- Pool capacity 2, maxPerCue 4: steal rule tests.
  CHECK(controller.configureSePool(2, 4));
  controller.takeEvents();
  const CueControllerStats baseline = controller.stats();
  {
    const PlayResult v1 = controller.playSe("se/PutGlass"); // priority P0 -> 3, seq oldest
    const PlayResult v2 = controller.playSe("se/Kiss");    // priority P1 -> 2
    CHECK(v1.ok());
    CHECK(v2.ok());
    CHECK_EQ_INT(controller.activeSeCount(), 2);
    CHECK_EQ_INT(controller.mixer().activeVoiceCount(), 2);
    controller.takeEvents();

    // Lower-priority incoming voice is rejected when the pool is full: the
    // lowest-priority resident is v2 (2) and the incoming voice is 1.
    PlayOptions low;
    low.priority = 1;
    const PlayResult rejected = controller.playSe("se/ArtNext", low);
    CHECK(rejected.status == CueStatus::PoolFull);
    CHECK_EQ_INT(rejected.playbackId, 0);
    CHECK_EQ_INT(controller.activeSeCount(), 2);
    CHECK_EQ_INT(controller.stats().poolFullRejects, baseline.poolFullRejects + 1);
    CHECK_EQ_INT(controller.stats().seStolen, baseline.seStolen);
    CHECK(controller.takeEvents().empty());

    // Default-priority incoming voice (v3, P0 -> 3) steals the lowest-priority
    // resident, v2 (P1 -> 2), even though v1 is older.
    const PlayResult v3 = controller.playSe("se/Drinking");
    CHECK(v3.ok());
    CHECK_EQ_INT(controller.activeSeCount(), 2);
    CHECK_EQ_INT(controller.stats().seStolen, baseline.seStolen + 1);
    CHECK_EQ_INT(controller.stats().seStarted, baseline.seStarted + 3);
    CHECK(!controller.stopSe(v2.playbackId, 0.0f)); // v2 was stolen
    {
      const std::vector<CueEvent> events = controller.takeEvents();
      CHECK_EQ_INT(events.size(), 2);
      if (events.size() == 2) {
        CHECK(events[0].type == CueEventType::SeStolen);
        CHECK(events[0].playbackId == v2.playbackId);
        CHECK(events[0].assetId == "se/Kiss");
        CHECK_EQ_INT(events[0].frame, 0);
        CHECK(events[1].type == CueEventType::SeStarted);
        CHECK(events[1].playbackId == v3.playbackId);
        CHECK(events[1].assetId == "se/Drinking");
      }
    }

    // High-priority incoming voice (10) faces v1 (priority 3, older) and v3
    // (priority 3, newer): the oldest of the lowest-priority voices (v1) goes.
    PlayOptions high;
    high.priority = 10;
    const PlayResult v4 = controller.playSe("se/ArtNext", high);
    CHECK(v4.ok());
    CHECK(!controller.stopSe(v1.playbackId, 0.0f)); // v1 (oldest at priority 3) was stolen
    {
      const std::vector<CueEvent> events = controller.takeEvents();
      CHECK_EQ_INT(events.size(), 2);
      if (events.size() == 2) {
        CHECK(events[0].type == CueEventType::SeStolen);
        CHECK(events[0].playbackId == v1.playbackId);
        CHECK(events[0].assetId == "se/PutGlass");
        CHECK(events[1].type == CueEventType::SeStarted);
        CHECK(events[1].playbackId == v4.playbackId);
      }
    }
    // Pool now holds v3 (priority 3) and v4 (priority 10).
    // Incoming priority 2 loses to the lowest victim (priority 3).
    PlayOptions mid;
    mid.priority = 2;
    const PlayResult full = controller.playSe("se/Kiss", mid);
    CHECK(full.status == CueStatus::PoolFull);
    CHECK_EQ_INT(controller.stats().poolFullRejects, baseline.poolFullRejects + 2);
    CHECK(controller.takeEvents().empty());

    // Incoming priority 3 ties the victim: oldest equal-priority (v3) is stolen.
    PlayOptions three;
    three.priority = 3;
    const PlayResult v5 = controller.playSe("se/Book_Open", three);
    CHECK(v5.ok());
    {
      const std::vector<CueEvent> events = controller.takeEvents();
      CHECK_EQ_INT(events.size(), 2);
      if (events.size() == 2) {
        CHECK(events[0].type == CueEventType::SeStolen);
        CHECK(events[0].playbackId == v3.playbackId);
        CHECK(events[0].assetId == "se/Drinking");
        CHECK(events[1].type == CueEventType::SeStarted);
        CHECK(events[1].playbackId == v5.playbackId);
      }
    }
    // Pool now holds v4 (priority 10) and v5 (priority 3).
    // Incoming priority 5 steals the lowest-priority voice (v5, priority 3).
    PlayOptions five;
    five.priority = 5;
    const PlayResult v6 = controller.playSe("se/CRIME", five);
    CHECK(v6.ok());
    {
      const std::vector<CueEvent> events = controller.takeEvents();
      CHECK_EQ_INT(events.size(), 2);
      if (events.size() == 2) {
        CHECK(events[0].type == CueEventType::SeStolen);
        CHECK(events[0].playbackId == v5.playbackId);
        CHECK(events[0].assetId == "se/Book_Open");
        CHECK(events[1].type == CueEventType::SeStarted);
        CHECK(events[1].playbackId == v6.playbackId);
      }
    }
    CHECK_EQ_INT(controller.stats().seStolen, baseline.seStolen + 4);
    CHECK_EQ_INT(controller.activeSeCount(), 2);
    // Remaining voices are v4 and v6.
    CHECK(controller.stopSe(v4.playbackId, 0.0f));
    CHECK(controller.stopSe(v6.playbackId, 0.0f));
    CHECK_EQ_INT(controller.activeSeCount(), 0);
    controller.takeEvents();
  }

  // --- Default asset priority (P0 -> 3, P1 -> 2) drives the steal decision.
  CHECK(controller.configureSePool(1, 4));
  {
    const PlayResult blackout = controller.playSe("se/Blackout"); // P1 -> priority 2
    CHECK(blackout.ok());
    controller.takeEvents();
    const PlayResult p0 = controller.playSe("se/PutGlass"); // P0 -> priority 3 > 2
    CHECK(p0.ok());
    {
      const std::vector<CueEvent> events = controller.takeEvents();
      CHECK_EQ_INT(events.size(), 2);
      if (events.size() == 2) {
        CHECK(events[0].type == CueEventType::SeStolen);
        CHECK(events[0].playbackId == blackout.playbackId);
        CHECK(events[1].type == CueEventType::SeStarted);
        CHECK(events[1].playbackId == p0.playbackId);
      }
    }
    // P1 incoming cannot steal the P0 voice.
    const PlayResult p1 = controller.playSe("se/Book_Open");
    CHECK(p1.status == CueStatus::PoolFull);
    CHECK(controller.stopSe(p0.playbackId, 0.0f));
    controller.takeEvents();
  }

  // --- Per-cue limit is evaluated before stealing.
  CHECK(controller.configureSePool(2, 1));
  {
    const PlayResult a = controller.playSe("se/PutGlass");
    const PlayResult b = controller.playSe("se/Kiss");
    CHECK(a.ok());
    CHECK(b.ok());
    controller.takeEvents();
    const uint64_t stolenBefore = controller.stats().seStolen;
    const uint64_t poolFullBefore = controller.stats().poolFullRejects;
    const uint64_t perCueBefore = controller.stats().perCueRejects;
    const PlayResult again = controller.playSe("se/PutGlass");
    CHECK(again.status == CueStatus::PerCueLimit);
    CHECK_EQ_INT(controller.stats().seStolen, stolenBefore);
    CHECK_EQ_INT(controller.stats().poolFullRejects, poolFullBefore);
    CHECK_EQ_INT(controller.stats().perCueRejects, perCueBefore + 1);
    CHECK_EQ_INT(controller.activeSeCount(), 2);
    controller.stopAllSe();
  }

  // ME assets are played through the same SFX/SE pool entry point.
  {
    controller.configureSePool(4, 4);
    const PlayResult r = controller.playSe("me/me001");
    CHECK(r.ok());
    CHECK(r.resolvedAssetId == "me/me001");
    CHECK_EQ_INT(controller.activeSeCount(), 1);
    CHECK(controller.playVoice("me/me001").status == CueStatus::WrongCategory);
    controller.stopAllSe();
  }
}

// ---------------------------------------------------------------------------
// Tests: Voice primary/queue slots, promotion, immediate stops
// ---------------------------------------------------------------------------

void testVoiceQueueAndPromotion() {
  CHECK(gManifestLoaded);
  MemoryCueAssetProvider provider;
  putConstClip(provider, "voice/EVE_000_000", 960, 0.1f);
  putConstClip(provider, "voice/EVE_010_000", 960, 0.2f);
  putConstClip(provider, "voice/EVE_020_000", 960, 0.3f);
  putConstClip(provider, "voice/SYS_NEWGAME_000", 960, 0.4f);
  CueController controller;
  CHECK(initController(controller, &provider));

  // --- Primary voice starts immediately.
  const PlayResult first = controller.playVoice("voice/EVE_000_000");
  CHECK(first.ok());
  CHECK(first.status == CueStatus::Ok);
  CHECK(first.resolvedAssetId == "voice/EVE_000_000");
  CHECK(first.resolvedCueName.empty());
  CHECK(first.playbackId != 0);
  CHECK(first.mixerVoice != kInvalidVoiceHandle);
  CHECK(controller.voicePrimaryActive());
  CHECK(!controller.voiceQueued());
  CHECK_EQ_INT(controller.activeVoiceCount(), 1);
  CHECK_EQ_INT(controller.mixer().activeVoiceCount(), 1);
  CHECK_EQ_INT(controller.stats().voiceStarted, 1);
  CHECK_EQ_INT(controller.stats().voiceQueued, 0);
  CHECK_EQ_INT(provider.clipLoads("voice/EVE_000_000"), 1);
  {
    const std::vector<CueEvent> events = controller.takeEvents();
    CHECK_EQ_INT(events.size(), 1);
    if (events.size() == 1) {
      CHECK(events[0].type == CueEventType::VoiceStarted);
      CHECK(events[0].playbackId == first.playbackId);
      CHECK_EQ_INT(events[0].frame, 0);
      CHECK(events[0].slot == BgmSlot::Auto);
      CHECK(events[0].assetId == "voice/EVE_000_000");
      CHECK(events[0].cueName.empty());
    }
  }

  // --- Second line queues (voiceSlots = 2); bare asset name resolves uniquely.
  const PlayResult second = controller.playVoice("EVE_010_000");
  CHECK(second.ok());
  CHECK(second.resolvedAssetId == "voice/EVE_010_000");
  CHECK(second.playbackId != 0);
  CHECK(second.playbackId != first.playbackId);
  CHECK(second.mixerVoice == kInvalidVoiceHandle);
  CHECK(controller.voicePrimaryActive());
  CHECK(controller.voiceQueued());
  CHECK_EQ_INT(controller.activeVoiceCount(), 2);
  CHECK_EQ_INT(controller.mixer().activeVoiceCount(), 1);
  CHECK_EQ_INT(controller.stats().voiceStarted, 1);
  CHECK_EQ_INT(controller.stats().voiceQueued, 1);
  CHECK_EQ_INT(provider.clipLoads("voice/EVE_010_000"), 1); // clip loaded when queued
  {
    const std::vector<CueEvent> events = controller.takeEvents();
    CHECK_EQ_INT(events.size(), 1);
    if (events.size() == 1) {
      CHECK(events[0].type == CueEventType::VoiceQueued);
      CHECK(events[0].playbackId == second.playbackId);
      CHECK_EQ_INT(events[0].frame, 0);
      CHECK(events[0].assetId == "voice/EVE_010_000");
    }
  }

  // --- Third line is rejected with VoiceBusy while primary + queue are occupied.
  const PlayResult thirdBusy = controller.playVoice("voice/EVE_020_000");
  CHECK(thirdBusy.status == CueStatus::VoiceBusy);
  CHECK(!thirdBusy.ok());
  CHECK(thirdBusy.resolvedAssetId == "voice/EVE_020_000");
  CHECK_EQ_INT(thirdBusy.playbackId, 0);
  CHECK(thirdBusy.mixerVoice == kInvalidVoiceHandle);
  CHECK_EQ_INT(controller.activeVoiceCount(), 2);
  CHECK_EQ_INT(controller.stats().voiceRejected, 1);
  CHECK_EQ_INT(controller.stats().voiceStarted, 1);
  CHECK_EQ_INT(controller.stats().voiceQueued, 1);
  {
    const std::vector<CueEvent> events = controller.takeEvents();
    CHECK_EQ_INT(events.size(), 1);
    if (events.size() == 1) {
      CHECK(events[0].type == CueEventType::VoiceRejected);
      CHECK_EQ_INT(events[0].playbackId, 0);
      CHECK(events[0].assetId == "voice/EVE_020_000");
      CHECK_EQ_INT(events[0].frame, 0);
    }
  }

  // --- Natural finish of the primary line promotes the queued line at the next
  //     quantum boundary (960-frame clip ends inside block 15, polled at 960).
  renderBlocks(controller, 15);
  CHECK_EQ_INT(controller.frameClock(), 960);
  CHECK_EQ_INT(controller.mixer().activeVoiceCount(), 0);
  CHECK(controller.voicePrimaryActive()); // not polled yet
  CHECK(controller.voiceQueued());
  CHECK_EQ_INT(controller.stats().voiceFinished, 0);
  CHECK(controller.takeEvents().empty());
  {
    const std::vector<float> out = renderBlock(controller); // block 16
    CHECK_EQ_INT(controller.frameClock(), 1024);
    CHECK_EQ_INT(controller.activeVoiceCount(), 1);
    CHECK(controller.voicePrimaryActive());
    CHECK(!controller.voiceQueued());
    CHECK_EQ_INT(controller.mixer().activeVoiceCount(), 1);
    CHECK_EQ_INT(controller.stats().voiceFinished, 1);
    CHECK_EQ_INT(controller.stats().voiceStarted, 2);
    CHECK_NEAR(leftOf(out), 0.2, 1e-6);
    CHECK_NEAR(rightOf(out), 0.2, 1e-6);
    const std::vector<CueEvent> events = controller.takeEvents();
    CHECK_EQ_INT(events.size(), 2);
    CHECK_EQ_INT(countEvents(events, CueEventType::VoiceFinished), 1);
    CHECK(hasEvent(events, CueEventType::VoiceStarted, second.playbackId));
    if (events.size() == 2) {
      CHECK(events[0].type == CueEventType::VoiceFinished);
      CHECK(events[0].playbackId == first.playbackId);
      CHECK_EQ_INT(events[0].frame, 960);
      CHECK(events[0].assetId == "voice/EVE_000_000");
      CHECK(events[1].type == CueEventType::VoiceStarted);
      CHECK(events[1].playbackId == second.playbackId);
      CHECK_EQ_INT(events[1].frame, 960);
      CHECK(events[1].assetId == "voice/EVE_010_000");
    }
  }

  // --- Immediate stop of the primary promotes the queued line synchronously.
  const uint64_t stopClock = controller.frameClock(); // 1024
  const PlayResult third = controller.playVoice("voice/EVE_020_000");
  CHECK(third.ok());
  CHECK(controller.voiceQueued());
  CHECK_EQ_INT(controller.stats().voiceQueued, 2);
  controller.takeEvents();
  CHECK(controller.stopVoice(second.playbackId, 0.0f));
  CHECK(!controller.stopVoice(second.playbackId, 0.0f));
  CHECK(!controller.voiceQueued());
  CHECK(controller.voicePrimaryActive());
  CHECK_EQ_INT(controller.activeVoiceCount(), 1);
  CHECK_EQ_INT(controller.mixer().activeVoiceCount(), 1);
  CHECK_EQ_INT(controller.stats().voiceStopped, 1);
  CHECK_EQ_INT(controller.stats().voiceStarted, 3);
  CHECK_EQ_INT(controller.frameClock(), stopClock);
  {
    const std::vector<CueEvent> events = controller.takeEvents();
    CHECK_EQ_INT(events.size(), 2);
    if (events.size() == 2) {
      CHECK(events[0].type == CueEventType::VoiceStopped);
      CHECK(events[0].playbackId == second.playbackId);
      CHECK_EQ_INT(events[0].frame, stopClock);
      CHECK(events[0].assetId == "voice/EVE_010_000");
      CHECK(events[1].type == CueEventType::VoiceStarted);
      CHECK(events[1].playbackId == third.playbackId);
      CHECK_EQ_INT(events[1].frame, stopClock);
      CHECK(events[1].assetId == "voice/EVE_020_000");
    }
  }

  // --- Stopping a queued line removes only the queue entry.
  const PlayResult fourth = controller.playVoice("voice/SYS_NEWGAME_000");
  CHECK(fourth.ok());
  CHECK(controller.voiceQueued());
  CHECK_EQ_INT(controller.stats().voiceQueued, 3);
  controller.takeEvents();
  CHECK(controller.stopVoice(fourth.playbackId, 0.0f));
  CHECK(!controller.stopVoice(fourth.playbackId, 0.0f));
  CHECK(!controller.voiceQueued());
  CHECK(controller.voicePrimaryActive());
  CHECK_EQ_INT(controller.activeVoiceCount(), 1);
  CHECK_EQ_INT(controller.stats().voiceStopped, 2);
  {
    const std::vector<CueEvent> events = controller.takeEvents();
    CHECK_EQ_INT(events.size(), 1);
    if (events.size() == 1) {
      CHECK(events[0].type == CueEventType::VoiceStopped);
      CHECK(events[0].playbackId == fourth.playbackId);
      CHECK_EQ_INT(events[0].frame, stopClock);
      CHECK(events[0].assetId == "voice/SYS_NEWGAME_000");
    }
  }

  // --- stopAllVoices emits queued stop first, then primary stop.
  const PlayResult fifth = controller.playVoice("voice/SYS_NEWGAME_000");
  CHECK(fifth.ok());
  CHECK(controller.voiceQueued());
  CHECK_EQ_INT(controller.stats().voiceQueued, 4);
  controller.takeEvents();
  controller.stopAllVoices();
  CHECK_EQ_INT(controller.activeVoiceCount(), 0);
  CHECK(!controller.voicePrimaryActive());
  CHECK(!controller.voiceQueued());
  CHECK_EQ_INT(controller.mixer().activeVoiceCount(), 0);
  CHECK_EQ_INT(controller.stats().voiceStopped, 4);
  {
    const std::vector<CueEvent> events = controller.takeEvents();
    CHECK_EQ_INT(events.size(), 2);
    if (events.size() == 2) {
      CHECK(events[0].type == CueEventType::VoiceStopped);
      CHECK(events[0].playbackId == fifth.playbackId);
      CHECK(events[0].assetId == "voice/SYS_NEWGAME_000");
      CHECK(events[1].type == CueEventType::VoiceStopped);
      CHECK(events[1].playbackId == third.playbackId);
      CHECK(events[1].assetId == "voice/EVE_020_000");
    }
  }
  controller.stopAllVoices(); // no-op
  CHECK(controller.takeEvents().empty());

  // --- Natural finish with an empty queue just finishes (no promotion).
  const PlayResult last = controller.playVoice("voice/SYS_NEWGAME_000");
  CHECK(last.ok());
  controller.takeEvents();
  renderBlocks(controller, 15);
  CHECK_EQ_INT(controller.frameClock(), stopClock + 960);
  CHECK_EQ_INT(controller.stats().voiceFinished, 1);
  renderBlock(controller);
  CHECK_EQ_INT(controller.frameClock(), stopClock + 1024);
  CHECK_EQ_INT(controller.activeVoiceCount(), 0);
  CHECK(!controller.voicePrimaryActive());
  CHECK_EQ_INT(controller.mixer().activeVoiceCount(), 0);
  CHECK_EQ_INT(controller.stats().voiceFinished, 2);
  CHECK_EQ_INT(controller.stats().voiceStarted, 4);
  {
    const std::vector<CueEvent> events = controller.takeEvents();
    CHECK_EQ_INT(events.size(), 1);
    if (events.size() == 1) {
      CHECK(events[0].type == CueEventType::VoiceFinished);
      CHECK(events[0].playbackId == last.playbackId);
      CHECK_EQ_INT(events[0].frame, stopClock + 960);
      CHECK(events[0].assetId == "voice/SYS_NEWGAME_000");
    }
  }
}

// ---------------------------------------------------------------------------
// Tests: automatic voice_active ducking attack/release and fade-out stops
// ---------------------------------------------------------------------------

void testVoiceFadeStopAndDuckRelease() {
  CHECK(gManifestLoaded);
  constexpr double kAttackFrames = 2400.0;   // 50 ms at 48 kHz
  constexpr double kReleaseFrames = 12000.0; // 250 ms at 48 kHz
  MemoryCueAssetProvider provider;
  putConstStream(provider, "bgm/bgm010", 48000, 0.5f, 61);
  putConstClip(provider, "voice/EVE_000_000", 48000, 0.25f);
  CueController controller;
  CHECK(initController(controller, &provider));

  PlayOptions bgmOpts;
  bgmOpts.fadeInMs = 0.0f;
  const PlayResult bgm = controller.playBgm("bgm/bgm010", bgmOpts);
  CHECK(bgm.ok());
  const PlayResult voice = controller.playVoice("voice/EVE_000_000");
  CHECK(voice.ok());
  controller.takeEvents();
  CHECK(!controller.isDuckTriggerActive("voice_active")); // updated at next boundary
  CHECK_NEAR(controller.duckFactor(), 1.0, 0.0);

  // --- Attack: 2400 frames over 64-frame quanta = 37.5 quanta.
  // k rendered blocks => k boundary advances of 64 frames each.
  {
    const std::vector<float> out = renderBlock(controller); // k = 1
    const double applied = 1.0 - (1.0 - kDuckGain) * 64.0 / kAttackFrames;
    CHECK_NEAR(controller.duckFactor(), applied, 1e-6);
    CHECK(controller.isDuckTriggerActive("voice_active"));
    CHECK_NEAR(leftOf(out), 0.5 * applied + 0.25, 1e-6);
    CHECK_NEAR(rightOf(out), 0.5 * applied + 0.25, 1e-6);
  }
  renderBlocks(controller, 36); // k = 37 total (2368 frames)
  {
    const double applied = 1.0 - (1.0 - kDuckGain) * 2368.0 / kAttackFrames;
    CHECK_NEAR(controller.duckFactor(), applied, 1e-6);
    CHECK_NEAR(controller.duckFactor(BusId::BGM), applied, 1e-6);
    CHECK_NEAR(controller.busGain(BusId::BGM), applied, 1e-6);
    CHECK_NEAR(controller.mixer().busVolume(BusId::BGM), applied, 1e-6);
    CHECK_NEAR(controller.baseBusGain(BusId::BGM), 1.0, 0.0);
    CHECK_NEAR(controller.duckFactor(BusId::SFX), 1.0, 0.0);
    CHECK_NEAR(controller.duckFactor(BusId::Voice), 1.0, 0.0);
    CHECK_NEAR(controller.busGain(BusId::Voice), 1.0, 0.0);
  }
  {
    const std::vector<float> out = renderBlock(controller); // k = 38 completes attack
    CHECK_NEAR(controller.duckFactor(), kDuckGain, 1e-6);
    CHECK_NEAR(controller.busGain(BusId::BGM), kDuckGain, 1e-6);
    CHECK_NEAR(controller.mixer().busVolume(BusId::BGM), kDuckGain, 1e-6);
    const double expected = 0.5 * kDuckGain + 0.25;
    CHECK_NEAR(leftOf(out), expected, 1e-6);
    CHECK_NEAR(rightOf(out), expected, 1e-6);
  }
  CHECK_EQ_INT(controller.frameClock(), 38 * 64);

  // --- Fade-out stop: 50 ms = 2400 frames = 37.5 quanta. The duck stays fully
  //     engaged while the voice fades, then releases starting at the boundary
  //     where the voice is removed (the same boundary the release begins).
  CHECK(controller.stopVoice(voice.playbackId, 50.0f));
  CHECK(!controller.stopVoice(voice.playbackId, 50.0f)); // already stopping
  renderBlocks(controller, 37);
  CHECK_EQ_INT(controller.frameClock(), 38 * 64 + 37 * 64);
  CHECK(controller.voicePrimaryActive());
  CHECK_EQ_INT(controller.activeVoiceCount(), 1);
  CHECK_EQ_INT(controller.stats().voiceStopped, 0);
  CHECK(controller.takeEvents().empty());
  CHECK_NEAR(controller.duckFactor(), kDuckGain, 1e-6);
  {
    const uint64_t boundary = controller.frameClock(); // 4800
    const std::vector<float> out = renderBlock(controller); // completes fade (38th)
    CHECK_EQ_INT(boundary, 4800);
    CHECK_EQ_INT(controller.frameClock(), 4800 + 64);
    CHECK(!controller.voicePrimaryActive());
    CHECK_EQ_INT(controller.activeVoiceCount(), 0);
    CHECK(!controller.mixer().isVoiceActive(voice.mixerVoice));
    CHECK_EQ_INT(controller.mixer().activeVoiceCount(), 1); // only the BGM stream remains
    CHECK_EQ_INT(controller.stats().voiceStopped, 1);
    const double releaseGain = kDuckGain + (1.0 - kDuckGain) * 64.0 / kReleaseFrames;
    CHECK_NEAR(controller.duckFactor(), releaseGain, 1e-6);
    CHECK_NEAR(controller.busGain(BusId::BGM), releaseGain, 1e-6);
    CHECK_NEAR(leftOf(out), 0.5 * releaseGain, 1e-6);
    CHECK_NEAR(rightOf(out), 0.5 * releaseGain, 1e-6);
    const std::vector<CueEvent> events = controller.takeEvents();
    CHECK_EQ_INT(events.size(), 1);
    if (events.size() == 1) {
      CHECK(events[0].type == CueEventType::VoiceStopped);
      CHECK(events[0].playbackId == voice.playbackId);
      CHECK_EQ_INT(events[0].frame, 4800);
      CHECK(events[0].assetId == "voice/EVE_000_000");
    }
  }
  CHECK(!controller.isDuckTriggerActive("voice_active"));

  // --- Release: 12000 frames over 64-frame quanta = 187.5 quanta (188 blocks).
  renderBlocks(controller, 186); // release steps m = 1..187 (11968 frames)
  CHECK_EQ_INT(controller.frameClock(), 4800 + 64 + 186 * 64);
  {
    const double gain = kDuckGain + (1.0 - kDuckGain) * 11968.0 / kReleaseFrames;
    CHECK_NEAR(controller.duckFactor(), gain, 1e-6);
    CHECK_NEAR(controller.busGain(BusId::BGM), gain, 1e-6);
    CHECK_NEAR(controller.mixer().busVolume(BusId::BGM), gain, 1e-6);
  }
  {
    const std::vector<float> out = renderBlock(controller); // m = 188 completes release
    CHECK_NEAR(controller.duckFactor(), 1.0, 1e-6);
    CHECK_NEAR(controller.busGain(BusId::BGM), 1.0, 1e-6);
    CHECK_NEAR(controller.mixer().busVolume(BusId::BGM), 1.0, 1e-6);
    CHECK_NEAR(leftOf(out), 0.5, 1e-6);
    CHECK_NEAR(rightOf(out), 0.5, 1e-6);
  }
  CHECK(controller.takeEvents().empty());
}

// ---------------------------------------------------------------------------
// Tests: per-cue duckGain overrides (strengthen, weaken, clamp)
// ---------------------------------------------------------------------------

void testDuckGainOverrides() {
  CHECK(gManifestLoaded);

  // --- Override 0.25 strengthens the automatic duck.
  {
    MemoryCueAssetProvider provider;
    putConstStream(provider, "bgm/bgm010", 48000, 0.5f);
    putConstClip(provider, "voice/EVE_000_000", 48000, 0.25f);
    CueController controller;
    CHECK(initController(controller, &provider));
    PlayOptions bgmOpts;
    bgmOpts.fadeInMs = 0.0f;
    CHECK(controller.playBgm("bgm/bgm010", bgmOpts).ok());
    PlayOptions voiceOpts;
    voiceOpts.duckGain = 0.25f;
    const PlayResult voice = controller.playVoice("voice/EVE_000_000", voiceOpts);
    CHECK(voice.ok());
    controller.takeEvents();

    {
      const std::vector<float> out = renderBlock(controller);
      const double applied = 1.0 - (1.0 - 0.25) * 64.0 / 2400.0;
      CHECK_NEAR(controller.duckFactor(), applied, 1e-6);
      CHECK_NEAR(leftOf(out), 0.5 * applied + 0.25, 1e-6);
    }
    renderBlocks(controller, 37); // 38 blocks total
    CHECK_NEAR(controller.duckFactor(), 0.25, 1e-6);
    {
      const std::vector<float> out = renderBlock(controller); // steady state check
      CHECK_NEAR(leftOf(out), 0.5 * 0.25 + 0.25, 1e-6);
      CHECK_NEAR(rightOf(out), 0.5 * 0.25 + 0.25, 1e-6);
    }
    // Release uses the rule's release time from the overridden gain 0.25.
    const uint64_t stoppedAt = controller.frameClock();
    controller.stopAllVoices();
    {
      const std::vector<float> out = renderBlock(controller);
      const double releaseGain = 0.25 + 0.75 * 64.0 / 12000.0;
      CHECK_NEAR(controller.duckFactor(), releaseGain, 1e-6);
      CHECK_NEAR(leftOf(out), 0.5 * releaseGain, 1e-6);
    }
    const std::vector<CueEvent> events = controller.takeEvents();
    CHECK_EQ_INT(events.size(), 1);
    if (events.size() == 1) {
      CHECK(events[0].type == CueEventType::VoiceStopped);
      CHECK(events[0].playbackId == voice.playbackId);
      CHECK_EQ_INT(events[0].frame, stoppedAt);
    }
  }

  // --- Override 2.0 clamps to 1.0 => effectively no duck; trigger still active.
  {
    MemoryCueAssetProvider provider;
    putConstStream(provider, "bgm/bgm010", 48000, 0.5f);
    putConstClip(provider, "voice/EVE_010_000", 48000, 0.3f);
    CueController controller;
    CHECK(initController(controller, &provider));
    PlayOptions bgmOpts;
    bgmOpts.fadeInMs = 0.0f;
    CHECK(controller.playBgm("bgm/bgm010", bgmOpts).ok());
    PlayOptions voiceOpts;
    voiceOpts.duckGain = 2.0f;
    CHECK(controller.playVoice("voice/EVE_010_000", voiceOpts).ok());
    controller.takeEvents();
    {
      const std::vector<float> out = renderBlock(controller);
      CHECK(controller.isDuckTriggerActive("voice_active"));
      CHECK_NEAR(controller.duckFactor(), 1.0, 1e-6);
      CHECK_NEAR(leftOf(out), 0.5 + 0.3, 1e-6);
      CHECK_NEAR(rightOf(out), 0.5 + 0.3, 1e-6);
    }
    renderBlocks(controller, 50);
    CHECK_NEAR(controller.duckFactor(), 1.0, 1e-6);
    CHECK_NEAR(controller.busGain(BusId::BGM), 1.0, 1e-6);
  }

  // --- Override 0.0 / negative falls back to the manifest rule gain 0.398.
  {
    MemoryCueAssetProvider provider;
    putConstStream(provider, "bgm/bgm010", 48000, 0.5f);
    putConstClip(provider, "voice/EVE_000_000", 48000, 0.25f);
    CueController controller;
    CHECK(initController(controller, &provider));
    PlayOptions bgmOpts;
    bgmOpts.fadeInMs = 0.0f;
    CHECK(controller.playBgm("bgm/bgm010", bgmOpts).ok());
    PlayOptions voiceOpts;
    voiceOpts.duckGain = -0.5f;
    CHECK(controller.playVoice("voice/EVE_000_000", voiceOpts).ok());
    controller.takeEvents();
    renderBlocks(controller, 38);
    CHECK_NEAR(controller.duckFactor(), kDuckGain, 1e-6);
    {
      const std::vector<float> out = renderBlock(controller);
      CHECK_NEAR(leftOf(out), 0.5 * kDuckGain + 0.25, 1e-6);
    }
  }

  // --- Override 0.8 weakens the automatic duck relative to 0.398.
  {
    MemoryCueAssetProvider provider;
    putConstStream(provider, "bgm/bgm010", 48000, 0.5f);
    putConstClip(provider, "voice/EVE_000_000", 48000, 0.25f);
    CueController controller;
    CHECK(initController(controller, &provider));
    PlayOptions bgmOpts;
    bgmOpts.fadeInMs = 0.0f;
    CHECK(controller.playBgm("bgm/bgm010", bgmOpts).ok());
    PlayOptions voiceOpts;
    voiceOpts.duckGain = 0.8f;
    CHECK(controller.playVoice("voice/EVE_000_000", voiceOpts).ok());
    controller.takeEvents();
    renderBlocks(controller, 38);
    CHECK_NEAR(controller.duckFactor(), 0.8, 1e-6);
    {
      const std::vector<float> out = renderBlock(controller);
      CHECK_NEAR(leftOf(out), 0.5 * 0.8 + 0.25, 1e-6);
    }
  }
}

// ---------------------------------------------------------------------------
// Tests: manual duck triggers, priority/gain/id rules, bus targeting, removal
// ---------------------------------------------------------------------------

void testManualDuckTriggers() {
  CHECK(gManifestLoaded);
  MemoryCueAssetProvider provider;
  CueController controller;
  CHECK(initController(controller, &provider));

  CHECK_EQ_INT(controller.duckTriggerCount(), 1);
  CHECK(controller.hasDuckTrigger("voice_active"));
  CHECK(!controller.isDuckTriggerActive("voice_active"));
  CHECK(!controller.setDuckTriggerActive("voice_active", true)); // automatic rule
  CHECK(!controller.setDuckTrigger("", BusId::BGM, 0.5f, 1, 10.0f, 10.0f));
  CHECK(!controller.setDuckTrigger("badbus", BusId::Count, 0.5f, 1, 10.0f, 10.0f));
  CHECK(!controller.setDuckTrigger("badbus2", static_cast<BusId>(99), 0.5f, 1, 10.0f, 10.0f));
  CHECK(!controller.setDuckTriggerActive("missing", true));
  CHECK(!controller.clearDuckTrigger("missing"));
  CHECK(!controller.isDuckTriggerActive("missing"));
  CHECK(!controller.hasDuckTrigger("missing"));
  CHECK_EQ_INT(controller.duckTriggerCount(), 1);

  // Add manual trigger: attack 10 ms (480), release 20 ms (960).
  CHECK(controller.setDuckTrigger("menu_pause", BusId::BGM, 0.5f, 10, 10.0f, 20.0f));
  CHECK_EQ_INT(controller.duckTriggerCount(), 2);
  CHECK(controller.hasDuckTrigger("menu_pause"));
  CHECK(!controller.isDuckTriggerActive("menu_pause"));
  // Inactive trigger has no effect.
  {
    const std::vector<float> out = render(controller, 64);
    CHECK(allZero(out));
    CHECK_NEAR(controller.duckFactor(), 1.0, 0.0);
  }
  CHECK(controller.setDuckTriggerActive("menu_pause", true));
  CHECK(controller.isDuckTriggerActive("menu_pause"));
  {
    const std::vector<float> out = renderBlock(controller); // attack block 1
    const double expected = 1.0 - 0.5 * 64.0 / 480.0;
    CHECK_NEAR(controller.duckFactor(), expected, 1e-6);
    CHECK_NEAR(controller.duckFactor(BusId::BGM), expected, 1e-6);
    CHECK_NEAR(controller.busGain(BusId::BGM), expected, 1e-6);
    CHECK_NEAR(controller.mixer().busVolume(BusId::BGM), expected, 1e-6);
    CHECK_NEAR(controller.duckFactor(BusId::SFX), 1.0, 0.0);
    CHECK_NEAR(controller.duckFactor(BusId::Voice), 1.0, 0.0);
    CHECK_NEAR(controller.duckFactor(BusId::Master), 1.0, 0.0);
    CHECK(allZero(out));
  }
  renderBlocks(controller, 6); // blocks 2..7 (448 frames total)
  CHECK_NEAR(controller.duckFactor(), 1.0 - 0.5 * 448.0 / 480.0, 1e-6);
  renderBlock(controller); // block 8 (512 >= 480) completes attack
  CHECK_NEAR(controller.duckFactor(), 0.5, 1e-6);
  CHECK_NEAR(controller.busGain(BusId::BGM), 0.5, 1e-6);

  // Update in place: gain 0.4, attack 5 ms (240), release 15 ms (720).
  CHECK(controller.setDuckTrigger("menu_pause", BusId::BGM, 0.4f, 12, 5.0f, 15.0f));
  CHECK_EQ_INT(controller.duckTriggerCount(), 2);
  CHECK(controller.isDuckTriggerActive("menu_pause")); // still active/manual
  {
    const std::vector<float> out = renderBlock(controller);
    CHECK_NEAR(controller.duckFactor(), 0.5 - 0.1 * 64.0 / 240.0, 1e-6);
    CHECK(allZero(out));
  }
  renderBlocks(controller, 3); // 4 blocks total = 256 >= 240
  CHECK_NEAR(controller.duckFactor(), 0.4, 1e-6);

  // Gain/parameter clamping: gain > 1 clamps to 1, negative clamps to 0.
  CHECK(controller.setDuckTrigger("menu_pause", BusId::BGM, 2.5f, 12, 5.0f, 15.0f));
  renderBlock(controller); // target 1.0 -> release from 0.4 over 15 ms (720 frames)
  CHECK_NEAR(controller.duckFactor(), 0.4 + 0.6 * 64.0 / 720.0, 1e-6);
  CHECK(controller.clearDuckTrigger("menu_pause"));
  CHECK_EQ_INT(controller.duckTriggerCount(), 1);
  CHECK(!controller.hasDuckTrigger("menu_pause"));
  // With the trigger removed, the envelope keeps releasing with the stored
  // release time (720 frames) from its current applied value.
  {
    const double before = controller.duckFactor();
    renderBlock(controller);
    // Elapsed was 64; after another 64 the total is 128 of 720.
    CHECK_NEAR(controller.duckFactor(), 0.4 + 0.6 * 128.0 / 720.0, 1e-6);
    CHECK(controller.duckFactor() > before);
  }
  renderBlocks(controller, 9); // total 11 blocks = 704 < 720
  CHECK_NEAR(controller.duckFactor(), 0.4 + 0.6 * 704.0 / 720.0, 1e-6);
  renderBlock(controller); // 12th block completes release
  CHECK_NEAR(controller.duckFactor(), 1.0, 1e-6);
  CHECK_NEAR(controller.busGain(BusId::BGM), 1.0, 1e-6);

  // --- Manual trigger on SFX with zero attack/release: applies immediately and
  //     composes with the bus base gain; other buses are unaffected.
  controller.setBusGain(BusId::SFX, 0.8f);
  CHECK(controller.setDuckTrigger("sfx_duck", BusId::SFX, 0.5f, 5, 0.0f, 0.0f));
  CHECK(controller.setDuckTriggerActive("sfx_duck", true));
  renderBlock(controller);
  CHECK_NEAR(controller.duckFactor(BusId::SFX), 0.5, 1e-6);
  CHECK_NEAR(controller.duckFactor(BusId::BGM), 1.0, 1e-6);
  CHECK_NEAR(controller.busGain(BusId::SFX), 0.4, 1e-6);
  CHECK_NEAR(controller.baseBusGain(BusId::SFX), 0.8, 1e-6);
  CHECK_NEAR(controller.mixer().busVolume(BusId::SFX), 0.4, 1e-6);
  CHECK_NEAR(controller.mixer().busVolume(BusId::BGM), 1.0, 1e-6);
  CHECK(controller.setDuckTriggerActive("sfx_duck", false));
  renderBlock(controller);
  CHECK_NEAR(controller.duckFactor(BusId::SFX), 1.0, 1e-6);
  CHECK_NEAR(controller.busGain(BusId::SFX), 0.8, 1e-6);
  CHECK_NEAR(controller.mixer().busVolume(BusId::SFX), 0.8, 1e-6);

  // --- clearAllDuckTriggers removes every trigger including the automatic one.
  CHECK(controller.setDuckTrigger("hold", BusId::BGM, 0.25f, 1, 0.0f, 0.0f));
  CHECK(controller.setDuckTriggerActive("hold", true));
  renderBlock(controller);
  CHECK_NEAR(controller.duckFactor(BusId::BGM), 0.25, 1e-6);
  const size_t countBefore = controller.duckTriggerCount();
  CHECK(countBefore >= 3);
  controller.clearAllDuckTriggers();
  CHECK_EQ_INT(controller.duckTriggerCount(), 0);
  CHECK(!controller.hasDuckTrigger("voice_active"));
  CHECK(!controller.hasDuckTrigger("hold"));
  CHECK(!controller.isDuckTriggerActive("hold"));
  CHECK(!controller.setDuckTriggerActive("hold", true));
  renderBlock(controller); // release duration 0 from "hold" => immediately 1.0
  CHECK_NEAR(controller.duckFactor(BusId::BGM), 1.0, 1e-6);
  CHECK_NEAR(controller.duckFactor(BusId::BGM), controller.duckFactor(), 1e-6);
  CHECK_NEAR(controller.duckFactor(BusId::Count), 1.0, 0.0);
  CHECK_NEAR(controller.duckFactor(static_cast<BusId>(99)), 1.0, 0.0);
  CHECK(controller.hasDuckTrigger("hold") == false);

  // --- Tie-breaking from a fresh controller/reset envelope.
  {
    CueController tie;
    CHECK(initController(tie, &provider));
    CHECK(tie.setDuckTrigger("a", BusId::BGM, 0.4f, 10, 50.0f, 100.0f)); // 2400 frames
    CHECK(tie.setDuckTrigger("b", BusId::BGM, 0.4f, 10, 10.0f, 100.0f)); // 480 frames
    CHECK(tie.setDuckTrigger("c", BusId::BGM, 0.4f, 20, 5.0f, 100.0f));  // 240 frames
    CHECK(tie.setDuckTriggerActive("a", true));
    CHECK(tie.setDuckTriggerActive("b", true));
    renderBlock(tie);
    // Equal gain and priority: lexicographically smaller id "a" wins (attack 2400).
    CHECK_NEAR(tie.duckFactor(), 1.0 - 0.6 * 64.0 / 2400.0, 1e-6);
  }
  {
    CueController tie;
    CHECK(initController(tie, &provider));
    CHECK(tie.setDuckTrigger("a", BusId::BGM, 0.4f, 10, 50.0f, 100.0f));
    CHECK(tie.setDuckTrigger("b", BusId::BGM, 0.4f, 10, 10.0f, 100.0f));
    CHECK(tie.setDuckTrigger("c", BusId::BGM, 0.4f, 20, 5.0f, 100.0f));
    CHECK(tie.setDuckTriggerActive("b", true));
    CHECK(tie.setDuckTriggerActive("c", true));
    renderBlock(tie);
    // Equal gain: higher priority "c" wins (attack 240 frames).
    CHECK_NEAR(tie.duckFactor(), 1.0 - 0.6 * 64.0 / 240.0, 1e-6);
  }
  {
    CueController tie;
    CHECK(initController(tie, &provider));
    CHECK(tie.setDuckTrigger("mild", BusId::BGM, 0.7f, 100, 10.0f, 100.0f)); // 480
    CHECK(tie.setDuckTrigger("strong", BusId::BGM, 0.3f, 5, 20.0f, 100.0f));  // 960
    CHECK(tie.setDuckTrigger("mid", BusId::BGM, 0.5f, 50, 5.0f, 100.0f));     // 240
    CHECK(tie.setDuckTriggerActive("mild", true));
    CHECK(tie.setDuckTriggerActive("strong", true));
    CHECK(tie.setDuckTriggerActive("mid", true));
    renderBlock(tie);
    // Strongest attenuation (minimum gain 0.3) wins regardless of priority; its
    // attack time (960 frames) is used when ducking deeper.
    CHECK_NEAR(tie.duckFactor(), 1.0 - 0.7 * 64.0 / 960.0, 1e-6);
    renderBlocks(tie, 14); // 15 blocks = 960 frames completes attack
    CHECK_NEAR(tie.duckFactor(), 0.3, 1e-6);
    // Switch to a weaker active trigger mid-stream: recovering upward uses the
    // chosen rule's release time (100 ms = 4800 frames; "mid" selected when
    // "strong" is deactivated).
    CHECK(tie.setDuckTriggerActive("strong", false));
    renderBlock(tie);
    CHECK_NEAR(tie.duckFactor(), 0.3 + 0.2 * 64.0 / 4800.0, 1e-6);
  }
}

// ---------------------------------------------------------------------------
// Tests: mixing bus routing, bus/master gain, pan laws, clipping, int16 output
// ---------------------------------------------------------------------------

void testMixingBusGainsAndPan() {
  CHECK(gManifestLoaded);
  MemoryCueAssetProvider provider;
  provider.putStreamClip("bgm/bgm010", makeStereoClip(48000, 0.4f, 0.5f));
  provider.putClip("se/PutGlass", makeStereoClip(48000, 0.2f, 0.3f));
  provider.putClip("me/me001", makeStereoClip(48000, 0.1f, 0.1f));
  provider.putClip("se/ArtNext", makeStereoClip(48000, 1.0f, -1.0f));
  provider.putClip("voice/EVE_000_000", makeMonoClip(48000, 0.5f));
  provider.putClip("voice/EVE_010_000", makeStereoClip(48000, 0.4f, 0.2f));
  provider.putClip("voice/EVE_020_000", makeMonoClip(48000, 0.25f));

  CueController controller;
  CHECK(initController(controller, &provider));

  // --- Base mix: BGM + SE + ME (ME routes to SFX).
  PlayOptions bgmOpts;
  bgmOpts.fadeInMs = 0.0f;
  const PlayResult bgm = controller.playBgm("bgm/bgm010", bgmOpts);
  const PlayResult se = controller.playSe("se/PutGlass");
  const PlayResult me = controller.playSe("me/me001");
  CHECK(bgm.ok());
  CHECK(se.ok());
  CHECK(me.ok());
  controller.takeEvents();
  {
    const std::vector<float> out = renderBlock(controller);
    CHECK_NEAR(leftOf(out), 0.4 + 0.2 + 0.1, 1e-6);
    CHECK_NEAR(rightOf(out), 0.5 + 0.3 + 0.1, 1e-6);
    CHECK_NEAR(leftOf(out, 63), 0.4 + 0.2 + 0.1, 1e-6);
  }

  // --- SFX bus gain scales SE and ME together, not BGM.
  controller.setBusGain(BusId::SFX, 0.5f);
  CHECK_NEAR(controller.baseBusGain(BusId::SFX), 0.5, 1e-6);
  CHECK_NEAR(controller.busGain(BusId::SFX), 0.5, 1e-6);
  CHECK_NEAR(controller.mixer().busVolume(BusId::SFX), 0.5, 1e-6);
  CHECK_NEAR(controller.mixer().busVolume(BusId::BGM), 1.0, 1e-6);
  {
    const std::vector<float> out = renderBlock(controller);
    CHECK_NEAR(leftOf(out), 0.4 + 0.5 * (0.2 + 0.1), 1e-6);
    CHECK_NEAR(rightOf(out), 0.5 + 0.5 * (0.3 + 0.1), 1e-6);
  }

  // --- Master gain applies once to the summed mix.
  controller.setBusGain(BusId::Master, 0.5f);
  CHECK_NEAR(controller.baseBusGain(BusId::Master), 0.5, 1e-6);
  CHECK_NEAR(controller.busGain(BusId::Master), 0.5, 1e-6);
  CHECK_NEAR(controller.mixer().busVolume(BusId::Master), 0.5, 1e-6);
  {
    const std::vector<float> out = renderBlock(controller);
    CHECK_NEAR(leftOf(out), 0.5 * (0.4 + 0.5 * 0.3), 1e-6);
    CHECK_NEAR(rightOf(out), 0.5 * (0.5 + 0.5 * 0.4), 1e-6);
  }
  // Bus and voice gains clamp to [0, 4]; output clamps to [-1, 1].
  controller.setBusGain(BusId::Master, 10.0f);
  CHECK_NEAR(controller.baseBusGain(BusId::Master), 4.0, 1e-6);
  CHECK_NEAR(controller.busGain(BusId::Master), 4.0, 1e-6);
  CHECK_NEAR(controller.mixer().busVolume(BusId::Master), 4.0, 1e-6);
  {
    const std::vector<float> out = renderBlock(controller);
    CHECK_NEAR(leftOf(out), 1.0, 0.0);
    CHECK_NEAR(rightOf(out), 1.0, 0.0);
  }
  controller.setBusGain(BusId::Master, 1.0f);
  controller.setBusGain(BusId::SFX, 0.0f);
  CHECK_NEAR(controller.busGain(BusId::SFX), 0.0, 0.0);
  {
    const std::vector<float> out = renderBlock(controller);
    CHECK_NEAR(leftOf(out), 0.4, 1e-6); // only BGM remains
    CHECK_NEAR(rightOf(out), 0.5, 1e-6);
  }
  controller.setBusGain(BusId::SFX, 1.0f);
  controller.stopAllBgm(0.0f);
  controller.stopAllSe();
  controller.takeEvents();
  {
    const std::vector<float> out = renderBlock(controller);
    CHECK(allZero(out));
  }

  // --- Mono voice pan law: constant power (center = cos(pi/4)).
  {
    const PlayResult v = controller.playVoice("voice/EVE_000_000");
    CHECK(v.ok());
    const std::vector<float> out = renderBlock(controller);
    CHECK_NEAR(leftOf(out), 0.5 * kSqrtHalf, 1e-6);
    CHECK_NEAR(rightOf(out), 0.5 * kSqrtHalf, 1e-6);
    // Voice ignores SFX bus gain.
    controller.setBusGain(BusId::SFX, 0.0f);
    const std::vector<float> out2 = renderBlock(controller);
    CHECK_NEAR(leftOf(out2), 0.5 * kSqrtHalf, 1e-6);
    controller.setBusGain(BusId::SFX, 1.0f);
    controller.stopAllVoices();
  }
  {
    PlayOptions opts;
    opts.pan = -1.0f;
    CHECK(controller.playVoice("voice/EVE_000_000", opts).ok());
    const std::vector<float> out = renderBlock(controller);
    CHECK_NEAR(leftOf(out), 0.5, 1e-6);
    CHECK_NEAR(rightOf(out), 0.0, 1e-7);
    controller.stopAllVoices();
  }
  {
    PlayOptions opts;
    opts.pan = 1.0f;
    CHECK(controller.playVoice("voice/EVE_000_000", opts).ok());
    const std::vector<float> out = renderBlock(controller);
    CHECK_NEAR(leftOf(out), 0.0, 1e-6);
    CHECK_NEAR(rightOf(out), 0.5, 1e-6);
    controller.stopAllVoices();
  }
  {
    PlayOptions opts;
    opts.pan = -5.0f; // clamped to -1
    CHECK(controller.playVoice("voice/EVE_000_000", opts).ok());
    const std::vector<float> out = renderBlock(controller);
    CHECK_NEAR(leftOf(out), 0.5, 1e-6);
    CHECK_NEAR(rightOf(out), 0.0, 1e-7);
    controller.stopAllVoices();
  }
  {
    PlayOptions opts;
    opts.pan = 5.0f; // clamped to +1
    CHECK(controller.playVoice("voice/EVE_000_000", opts).ok());
    const std::vector<float> out = renderBlock(controller);
    CHECK_NEAR(leftOf(out), 0.0, 1e-6);
    CHECK_NEAR(rightOf(out), 0.5, 1e-6);
    controller.stopAllVoices();
  }
  // Volume is clamped to [0, 4]; mono center at volume 4 clips to +/-1.
  {
    PlayOptions opts;
    opts.volume = 10.0f;
    CHECK(controller.playVoice("voice/EVE_000_000", opts).ok());
    const std::vector<float> out = renderBlock(controller);
    CHECK_NEAR(leftOf(out), 1.0, 0.0);
    CHECK_NEAR(rightOf(out), 1.0, 0.0);
    controller.stopAllVoices();
  }
  {
    PlayOptions opts;
    opts.volume = 0.5f;
    CHECK(controller.playVoice("voice/EVE_000_000", opts).ok());
    const std::vector<float> out = renderBlock(controller);
    CHECK_NEAR(leftOf(out), 0.5 * 0.5 * kSqrtHalf, 1e-6);
    controller.stopAllVoices();
  }
  {
    PlayOptions opts;
    opts.volume = -1.0f; // clamped to 0
    CHECK(controller.playVoice("voice/EVE_000_000", opts).ok());
    const std::vector<float> out = renderBlock(controller);
    CHECK(allZero(out));
    controller.stopAllVoices();
  }
  // Voice bus gain scales voice output.
  {
    CHECK(controller.playVoice("voice/EVE_000_000").ok());
    controller.setBusGain(BusId::Voice, 0.5f);
    CHECK_NEAR(controller.busGain(BusId::Voice), 0.5, 1e-6);
    CHECK_NEAR(controller.mixer().busVolume(BusId::Voice), 0.5, 1e-6);
    const std::vector<float> out = renderBlock(controller);
    CHECK_NEAR(leftOf(out), 0.5 * kSqrtHalf * 0.5, 1e-6);
    CHECK_NEAR(rightOf(out), 0.5 * kSqrtHalf * 0.5, 1e-6);
    controller.setBusGain(BusId::Voice, 1.0f);
    controller.stopAllVoices();
  }

  // --- Stereo voice pan law: balance (center unity, pan attenuates opposite side).
  {
    CHECK(controller.playVoice("voice/EVE_010_000").ok());
    const std::vector<float> out = renderBlock(controller);
    CHECK_NEAR(leftOf(out), 0.4, 1e-6);
    CHECK_NEAR(rightOf(out), 0.2, 1e-6);
    controller.stopAllVoices();
  }
  {
    PlayOptions opts;
    opts.pan = 0.5f;
    CHECK(controller.playVoice("voice/EVE_010_000", opts).ok());
    const std::vector<float> out = renderBlock(controller);
    CHECK_NEAR(leftOf(out), 0.4 * 0.5, 1e-6);
    CHECK_NEAR(rightOf(out), 0.2, 1e-6);
    controller.stopAllVoices();
  }
  {
    PlayOptions opts;
    opts.pan = -0.5f;
    CHECK(controller.playVoice("voice/EVE_010_000", opts).ok());
    const std::vector<float> out = renderBlock(controller);
    CHECK_NEAR(leftOf(out), 0.4, 1e-6);
    CHECK_NEAR(rightOf(out), 0.2 * 0.5, 1e-6);
    controller.stopAllVoices();
  }

  // --- Full-scale stereo clip keeps +1/-1 and converts to +32767/-32767.
  {
    CHECK(controller.playSe("se/ArtNext").ok());
    std::vector<int16_t> pcm(64 * 2, 0);
    controller.renderInt16(pcm.data(), 64);
    CHECK_EQ_INT(pcm[0], 32767);
    CHECK_EQ_INT(pcm[1], -32767);
    CHECK_EQ_INT(pcm[2], 32767);
    CHECK_EQ_INT(pcm[3], -32767);
    CHECK_EQ_INT(pcm[2 * 64 - 2], 32767);
    CHECK_EQ_INT(pcm[2 * 64 - 1], -32767);
    for (int16_t sample : pcm) {
      CHECK(sample >= -32767 && sample <= 32767);
    }
    controller.stopAllSe();
    controller.takeEvents();
  }

  // --- BGM ducking composes multiplicatively with the BGM base gain; the Voice
  //     bus is not ducked and Master applies once after all buses.
  CHECK(initController(controller, &provider));
  CHECK(controller.playBgm("bgm/bgm010", bgmOpts).ok());
  CHECK(controller.playVoice("voice/EVE_020_000").ok());
  controller.takeEvents();
  renderBlocks(controller, 37);
  CHECK_NEAR(controller.duckFactor(), 1.0 - (1.0 - kDuckGain) * 2368.0 / 2400.0, 1e-6);
  {
    const std::vector<float> out = renderBlock(controller); // block 38: 0.398
    const double voicePart = 0.25 * kSqrtHalf;
    CHECK_NEAR(controller.duckFactor(), kDuckGain, 1e-6);
    CHECK_NEAR(controller.busGain(BusId::BGM), kDuckGain, 1e-6);
    CHECK_NEAR(controller.mixer().busVolume(BusId::BGM), kDuckGain, 1e-6);
    CHECK_NEAR(controller.baseBusGain(BusId::BGM), 1.0, 0.0);
    CHECK_NEAR(controller.duckFactor(BusId::SFX), 1.0, 0.0);
    CHECK_NEAR(controller.duckFactor(BusId::Voice), 1.0, 0.0);
    CHECK_NEAR(leftOf(out), 0.4 * kDuckGain + voicePart, 1e-5);
    CHECK_NEAR(rightOf(out), 0.5 * kDuckGain + voicePart, 1e-5);
  }
  controller.setBusGain(BusId::BGM, 0.5f);
  CHECK_NEAR(controller.baseBusGain(BusId::BGM), 0.5, 1e-6);
  CHECK_NEAR(controller.busGain(BusId::BGM), 0.5 * kDuckGain, 1e-6);
  CHECK_NEAR(controller.mixer().busVolume(BusId::BGM), 0.5 * kDuckGain, 1e-5);
  {
    const std::vector<float> out = renderBlock(controller);
    const double voicePart = 0.25 * kSqrtHalf;
    CHECK_NEAR(leftOf(out), 0.4 * 0.5 * kDuckGain + voicePart, 1e-5);
    CHECK_NEAR(rightOf(out), 0.5 * 0.5 * kDuckGain + voicePart, 1e-5);
  }
  controller.setBusGain(BusId::Master, 0.5f);
  {
    const std::vector<float> out = renderBlock(controller);
    const double voicePart = 0.25 * kSqrtHalf;
    CHECK_NEAR(leftOf(out), 0.5 * (0.4 * 0.5 * kDuckGain + voicePart), 1e-5);
    CHECK_NEAR(rightOf(out), 0.5 * (0.5 * 0.5 * kDuckGain + voicePart), 1e-5);
  }
  // Invalid bus IDs are ignored for set/apply and reported as 0 gain / 1 duck.
  controller.setBusGain(BusId::Count, 0.5f);
  controller.setBusGain(static_cast<BusId>(99), 0.5f);
  CHECK_NEAR(controller.baseBusGain(BusId::Count), 0.0, 0.0);
  CHECK_NEAR(controller.busGain(BusId::Count), 0.0, 0.0);
  CHECK_NEAR(controller.baseBusGain(static_cast<BusId>(99)), 0.0, 0.0);
  CHECK_NEAR(controller.busGain(static_cast<BusId>(99)), 0.0, 0.0);
  CHECK_NEAR(controller.duckFactor(BusId::Count), 1.0, 0.0);
  CHECK_NEAR(controller.duckFactor(static_cast<BusId>(99)), 1.0, 0.0);
  CHECK_NEAR(controller.mixer().busVolume(BusId::Master), 0.5, 1e-6);
  CHECK_NEAR(controller.mixer().busVolume(BusId::Voice), 1.0, 1e-6);

  // --- A non-constant (sine) SE clip passes through sample-accurately.
  provider.putClip("se/Kiss", makeSineStereoClip(48000, 440.0, 0.25));
  CHECK(initController(controller, &provider));
  CHECK(controller.playSe("se/Kiss").ok());
  controller.takeEvents();
  {
    const std::vector<float> out = render(controller, 512); // 8 quanta
    for (size_t n = 0; n < 512; ++n) {
      const double expected =
          0.25 * std::sin(2.0 * kPi * 440.0 * static_cast<double>(n) / 48000.0);
      CHECK_NEAR(leftOf(out, n), expected, 2e-5);
      CHECK_NEAR(rightOf(out, n), expected, 2e-5);
    }
  }
  controller.stopAllSe();
  controller.takeEvents();
}

// ---------------------------------------------------------------------------
// Tests: name helpers, provider utilities, constructor/setProvider
// ---------------------------------------------------------------------------

void testNameHelpersAndProvider() {
  CHECK(gManifestLoaded);

  CHECK(std::string(cueStatusName(CueStatus::Ok)) == "Ok");
  CHECK(std::string(cueStatusName(CueStatus::InvalidArgument)) == "InvalidArgument");
  CHECK(std::string(cueStatusName(CueStatus::ManifestNotLoaded)) == "ManifestNotLoaded");
  CHECK(std::string(cueStatusName(CueStatus::CueNotFound)) == "CueNotFound");
  CHECK(std::string(cueStatusName(CueStatus::AssetAmbiguous)) == "AssetAmbiguous");
  CHECK(std::string(cueStatusName(CueStatus::AssetUnavailable)) == "AssetUnavailable");
  CHECK(std::string(cueStatusName(CueStatus::NotPlayable)) == "NotPlayable");
  CHECK(std::string(cueStatusName(CueStatus::WrongCategory)) == "WrongCategory");
  CHECK(std::string(cueStatusName(CueStatus::PoolFull)) == "PoolFull");
  CHECK(std::string(cueStatusName(CueStatus::PerCueLimit)) == "PerCueLimit");
  CHECK(std::string(cueStatusName(CueStatus::VoiceBusy)) == "VoiceBusy");
  CHECK(std::string(cueStatusName(CueStatus::MixerRejected)) == "MixerRejected");
  CHECK(std::string(cueStatusName(static_cast<CueStatus>(250))) == "Unknown");

  CHECK(std::string(bgmSlotName(BgmSlot::A)) == "A");
  CHECK(std::string(bgmSlotName(BgmSlot::B)) == "B");
  CHECK(std::string(bgmSlotName(BgmSlot::Auto)) == "Auto");
  CHECK(std::string(bgmSlotName(static_cast<BgmSlot>(77))) == "Unknown");

  CHECK(std::string(bgmSlotStateName(BgmSlotState::Idle)) == "Idle");
  CHECK(std::string(bgmSlotStateName(BgmSlotState::FadingIn)) == "FadingIn");
  CHECK(std::string(bgmSlotStateName(BgmSlotState::Playing)) == "Playing");
  CHECK(std::string(bgmSlotStateName(BgmSlotState::FadingOut)) == "FadingOut");
  CHECK(std::string(bgmSlotStateName(BgmSlotState::Paused)) == "Paused");
  CHECK(std::string(bgmSlotStateName(static_cast<BgmSlotState>(77))) == "Unknown");

  CHECK(std::string(cueEventTypeName(CueEventType::BgmStarted)) == "BgmStarted");
  CHECK(std::string(cueEventTypeName(CueEventType::BgmFinished)) == "BgmFinished");
  CHECK(std::string(cueEventTypeName(CueEventType::BgmStopped)) == "BgmStopped");
  CHECK(std::string(cueEventTypeName(CueEventType::SeStarted)) == "SeStarted");
  CHECK(std::string(cueEventTypeName(CueEventType::SeFinished)) == "SeFinished");
  CHECK(std::string(cueEventTypeName(CueEventType::SeStopped)) == "SeStopped");
  CHECK(std::string(cueEventTypeName(CueEventType::SeStolen)) == "SeStolen");
  CHECK(std::string(cueEventTypeName(CueEventType::VoiceStarted)) == "VoiceStarted");
  CHECK(std::string(cueEventTypeName(CueEventType::VoiceQueued)) == "VoiceQueued");
  CHECK(std::string(cueEventTypeName(CueEventType::VoiceFinished)) == "VoiceFinished");
  CHECK(std::string(cueEventTypeName(CueEventType::VoiceStopped)) == "VoiceStopped");
  CHECK(std::string(cueEventTypeName(CueEventType::VoiceRejected)) == "VoiceRejected");
  CHECK(std::string(cueEventTypeName(static_cast<CueEventType>(250))) == "Unknown");

  // MemoryCueAssetProvider behavior and counters.
  MemoryCueAssetProvider provider;
  CHECK(provider.loadClip("se/PutGlass") == nullptr);
  CHECK(provider.openStream("bgm/bgm010") == nullptr);
  CHECK_EQ_INT(provider.clipLoads("se/PutGlass"), 1);
  CHECK_EQ_INT(provider.streamOpens("bgm/bgm010"), 1);
  CHECK_EQ_INT(provider.totalClipLoads(), 1);
  CHECK_EQ_INT(provider.totalStreamOpens(), 1);

  auto clip = makeStereoClip(320, 0.2f, 0.2f);
  provider.putClip("se/PutGlass", clip);
  provider.putStreamClip("bgm/bgm010", makeStereoClip(640, 0.1f, 0.1f), 32);
  CHECK(provider.loadClip("se/PutGlass") == clip);
  {
    auto stream = provider.openStream("bgm/bgm010");
    CHECK(stream != nullptr);
    if (stream != nullptr) {
      CHECK_EQ_INT(stream->sampleRate(), 48000);
      CHECK_EQ_INT(stream->channels(), 2);
      std::vector<float> buf(32 * 2, 0.0f);
      CHECK_EQ_INT(stream->readFrames(buf.data(), 32), 32);
      CHECK_NEAR(buf[0], 0.1, 1e-6);
    }
  }
  provider.putStreamFactory("bgm/bgm070",
                            [clip]() { return std::make_shared<MemoryAudioStream>(clip, 17); });
  {
    auto stream = provider.openStream("bgm/bgm070");
    CHECK(stream != nullptr);
    if (stream != nullptr) {
      std::vector<float> buf(32 * 2, 0.0f);
      CHECK_EQ_INT(stream->readFrames(buf.data(), 32), 17); // capped by factory stream
    }
  }
  provider.putStreamFactory("bgm/bgm070",
                            []() -> std::shared_ptr<AudioStream> { return nullptr; });
  CHECK(provider.openStream("bgm/bgm070") == nullptr);
  provider.putStreamFactory("bgm/bgm070", nullptr);
  CHECK(provider.openStream("bgm/bgm070") == nullptr);
  provider.putClip("se/PutGlass", nullptr);
  CHECK(provider.loadClip("se/PutGlass") == nullptr);
  provider.putStreamClip("bgm/bgm010", nullptr);
  CHECK(provider.openStream("bgm/bgm010") == nullptr);
  CHECK_EQ_INT(provider.clipLoads("se/PutGlass"), 3);
  CHECK(provider.totalClipLoads() >= 3);
  provider.clear();
  CHECK_EQ_INT(provider.totalClipLoads(), 0);
  CHECK_EQ_INT(provider.totalStreamOpens(), 0);
  CHECK_EQ_INT(provider.clipLoads("se/PutGlass"), 0);

  // Constructor, setProvider swap and init with error pointer.
  MemoryCueAssetProvider providerA;
  putConstClip(providerA, "se/PutGlass", 128, 0.2f);
  MemoryCueAssetProvider providerB;
  CueController constructed(gManifest, &providerA);
  CHECK(constructed.isLoaded());
  CHECK(constructed.sampleRate() == 48000);
  CHECK(constructed.quantumFrames() == 64);
  CHECK(constructed.mixer().sampleRate() == 48000);
  CHECK(constructed.playSe("PutGlass").ok());
  constructed.stopAllSe();
  constructed.setProvider(&providerB);
  {
    const PlayResult r = constructed.playSe("PutGlass");
    CHECK(r.status == CueStatus::AssetUnavailable);
    CHECK_EQ_INT(providerB.clipLoads("se/PutGlass"), 1);
  }
  std::string initError;
  CHECK(constructed.init(gManifest, &providerA, &initError));
  CHECK(constructed.playSe("PutGlass").ok());
  constructed.stopAllSe();
}

// ---------------------------------------------------------------------------
// Tests: manifest JSON parser/schema/referential-integrity validation
// ---------------------------------------------------------------------------

std::string replaceFirst(std::string text, const std::string& from, const std::string& to) {
  const size_t pos = text.find(from);
  if (pos != std::string::npos) {
    text.replace(pos, from.size(), to);
  }
  return text;
}

void expectManifestRejected(const std::string& json, const char* label) {
  CueManifest manifest;
  std::string error;
  const bool ok = manifest.loadFromJson(json, &error);
  if (ok) {
    std::cout << "    unexpected manifest acceptance: " << label << "\n";
  }
  CHECK(!ok);
  CHECK(!error.empty());
}

void expectManifestRejectedAfter(const std::string& from, const std::string& to,
                                 const char* label) {
  const std::string mutated = replaceFirst(minimalManifestJson(), from, to);
  if (mutated == minimalManifestJson()) {
    std::cout << "    mutation did not apply: " << label << "\n";
  }
  CHECK(mutated != minimalManifestJson());
  expectManifestRejected(mutated, label);
}

void testMinimalManifestAndValidation() {
  CHECK(gManifestLoaded);
  CHECK_EQ_INT(minimalManifestJson().find("\"schema\": \"dgps4.audio_cue_manifest/v1\""),
               minimalManifestJson().find("\"schema\": \"dgps4.audio_cue_manifest/v1\""));

  // --- Minimal valid manifest loads and reports its tables.
  CueManifest minimal;
  std::string error;
  CHECK(minimal.loadFromJson(minimalManifestJson(), &error));
  CHECK(error.empty());
  CHECK_EQ_INT(minimal.assets().size(), 4);
  CHECK_EQ_INT(minimal.cues().size(), 2);
  CHECK_EQ_INT(minimal.summary().b12Assets, 5);
  CHECK_EQ_INT(minimal.summary().waves, 4);
  CHECK_EQ_INT(minimal.summary().totalCues, 2);
  CHECK_EQ_INT(minimal.assetsByCategory("se").size(), 2);
  CHECK_EQ_INT(minimal.assetsByCategory("bgm").size(), 1);
  CHECK_EQ_INT(minimal.assetsByCategory("voice").size(), 1);
  CHECK(minimal.summary().wavesByCategory.at("se") == 2);
  const CueAssetInfo* loopSe = minimal.findAsset("se/LoopSe");
  CHECK(loopSe != nullptr);
  if (loopSe != nullptr) {
    CHECK(loopSe->defaultLoop);
    CHECK(loopSe->bus == "SFX");
    CHECK(loopSe->name == "LoopSe");
    CHECK_EQ_INT(loopSe->priorityScore, 3);
  }
  const CueAssetInfo* shot = minimal.findAsset("se/Shot");
  CHECK(shot != nullptr);
  if (shot != nullptr) {
    CHECK(!shot->defaultLoop);
    CHECK_EQ_INT(shot->priorityScore, 2);
  }
  const CueDefinition* loopCue = minimal.findCue("SC_LoopSe");
  CHECK(loopCue != nullptr);
  if (loopCue != nullptr) {
    CHECK(loopCue->isSoundCue());
    CHECK(loopCue->mode == "single");
    CHECK(loopCue->bus == "SFX");
    CHECK_EQ_INT(loopCue->variants.size(), 1);
    CHECK(minimal.resolveCueAssets("SC_LoopSe").size() == 1);
  }
  CHECK(minimal.controls().empty());
  CHECK(minimal.soundClassBuses().empty());
  CHECK(minimal.unmappedWaves().empty());
  CHECK_EQ_INT(minimal.summary().pendingConversion, 0);
  CHECK(minimal.mix().busGains.size() == 5);
  CHECK_EQ_INT(minimal.mix().ducking.size(), 1);

  // --- Controller with minimal manifest: defaultLoop SE loops in Auto mode.
  {
    MemoryCueAssetProvider provider;
    putConstStream(provider, "bgm/LoopBgm", 1000, 0.1f, 77);
    putConstClip(provider, "se/LoopSe", 200, 0.1f);
    putConstClip(provider, "se/Shot", 300, 0.2f);
    putConstClip(provider, "voice/Line", 400, 0.3f);
    CueController controller;
    CHECK(controller.init(minimal, &provider));
    CHECK_EQ_INT(controller.sePoolCapacity(), 4);
    CHECK_EQ_INT(controller.sePoolMaxPerCue(), 2);
    CHECK_EQ_INT(controller.duckTriggerCount(), 1);
    CHECK_NEAR(controller.baseBusGain(BusId::BGM), 1.0, 0.0);
    CHECK_NEAR(controller.baseBusGain(BusId::SFX), 1.0, 0.0);

    // SC_LoopSe -> se/LoopSe has flag "loop": Auto play loops past clip length.
    const PlayResult loopPlay = controller.playSe("SC_LoopSe");
    CHECK(loopPlay.ok());
    CHECK(loopPlay.resolvedCueName == "SC_LoopSe");
    CHECK(loopPlay.resolvedAssetId == "se/LoopSe");
    CHECK_EQ_INT(loopPlay.variantIndex, 0);
    controller.takeEvents();
    renderBlocks(controller, 6); // 384 frames > 200-frame clip
    CHECK_EQ_INT(controller.activeSeCount(), 1);
    CHECK_EQ_INT(controller.stats().seFinished, 0);
    {
      const std::vector<float> out = renderBlock(controller);
      CHECK_NEAR(leftOf(out), 0.1, 1e-6);
      CHECK_NEAR(rightOf(out), 0.1, 1e-6);
    }
    controller.stopAllSe();
    CHECK_EQ_INT(controller.activeSeCount(), 0);
    controller.takeEvents();

    // SC_Shot -> se/Shot does not loop: 300-frame clip ends naturally.
    const PlayResult shotPlay = controller.playSe("SC_Shot");
    CHECK(shotPlay.ok());
    CHECK(shotPlay.resolvedAssetId == "se/Shot");
    controller.takeEvents();
    const uint64_t shotStart = controller.frameClock();
    renderBlocks(controller, 4); // 256 frames < 300
    CHECK_EQ_INT(controller.activeSeCount(), 1);
    CHECK_EQ_INT(controller.stats().seFinished, 0);
    renderBlock(controller); // block 5 renders remaining 44 frames + silence
    CHECK_EQ_INT(controller.frameClock(), shotStart + 320);
    CHECK_EQ_INT(controller.activeSeCount(), 1); // not polled until next boundary
    renderBlock(controller); // block 6 boundary at shotStart + 320
    CHECK_EQ_INT(controller.activeSeCount(), 0);
    CHECK_EQ_INT(controller.stats().seFinished, 1);
    {
      const std::vector<CueEvent> events = controller.takeEvents();
      CHECK_EQ_INT(events.size(), 1);
      if (events.size() == 1) {
        CHECK(events[0].type == CueEventType::SeFinished);
        CHECK(events[0].playbackId == shotPlay.playbackId);
        CHECK_EQ_INT(events[0].frame, shotStart + 320);
        CHECK(events[0].assetId == "se/Shot");
        CHECK(events[0].cueName == "SC_Shot");
      }
    }

    // LoopBgm: manifest defaultLoop flag loops the 1000-frame stream in Auto mode.
    PlayOptions bgmOpts;
    bgmOpts.fadeInMs = 0.0f;
    const PlayResult bgmLoop = controller.playBgm("LoopBgm", bgmOpts);
    CHECK(bgmLoop.ok());
    CHECK(bgmLoop.resolvedAssetId == "bgm/LoopBgm");
    CHECK(!controller.bgmStatus(BgmSlot::A).once);
    controller.takeEvents();
    renderBlocks(controller, 25); // 1600 frames > 1000-frame stream
    CHECK(controller.bgmStatus(BgmSlot::A).state == BgmSlotState::Playing);
    CHECK_EQ_INT(controller.activeBgmCount(), 1);
    CHECK_EQ_INT(controller.stats().bgmFinished, 0);
    {
      const std::vector<float> out = renderBlock(controller);
      CHECK_NEAR(leftOf(out), 0.1, 1e-6);
      CHECK_NEAR(rightOf(out), 0.1, 1e-6);
    }
    controller.stopAllBgm(0.0f);
    CHECK_EQ_INT(controller.activeBgmCount(), 0);
    CHECK_EQ_INT(controller.stats().bgmStopped, 1);
    controller.takeEvents();

    // LoopMode::Once override finishes the same looping BGM asset at EOF.
    PlayOptions onceOpts = bgmOpts;
    onceOpts.loop = LoopMode::Once;
    const PlayResult bgmOnce = controller.playBgm("LoopBgm", onceOpts);
    CHECK(bgmOnce.ok());
    CHECK(controller.bgmStatus(BgmSlot::A).once);
    controller.takeEvents();
    const uint64_t onceStart = controller.frameClock();
    renderBlocks(controller, 16); // 1024 frames; stream ends at frame 1000 of block 16
    CHECK_EQ_INT(controller.frameClock(), onceStart + 1024);
    CHECK_EQ_INT(controller.activeBgmCount(), 1); // polled at next boundary
    CHECK_EQ_INT(controller.stats().bgmFinished, 0);
    {
      const std::vector<float> out = renderBlock(controller); // block 17 boundary
      CHECK(allZero(out));
      CHECK_EQ_INT(controller.activeBgmCount(), 0);
      CHECK(controller.bgmStatus(BgmSlot::A).state == BgmSlotState::Idle);
      CHECK_EQ_INT(controller.stats().bgmFinished, 1);
      const std::vector<CueEvent> events = controller.takeEvents();
      CHECK_EQ_INT(events.size(), 1);
      if (events.size() == 1) {
        CHECK(events[0].type == CueEventType::BgmFinished);
        CHECK(events[0].playbackId == bgmOnce.playbackId);
        CHECK_EQ_INT(events[0].frame, onceStart + 1024);
        CHECK(events[0].slot == BgmSlot::A);
        CHECK(events[0].assetId == "bgm/LoopBgm");
      }
    }

    // Voice line + queue on minimal manifest; voice_slots = 2 respected.
    const PlayResult line1 = controller.playVoice("Line");
    CHECK(line1.ok());
    CHECK(line1.resolvedAssetId == "voice/Line");
    const PlayResult line2 = controller.playVoice("voice/Line");
    CHECK(line2.ok());
    CHECK(line2.mixerVoice == kInvalidVoiceHandle);
    CHECK(controller.voicePrimaryActive());
    CHECK(controller.voiceQueued());
    CHECK_EQ_INT(controller.activeVoiceCount(), 2);
    controller.stopAllVoices();
    CHECK_EQ_INT(controller.activeVoiceCount(), 0);
    CHECK_EQ_INT(controller.mixer().activeVoiceCount(), 0);
  }

  // --- Missing file path.
  {
    CueManifest missing;
    std::string fileError;
    CHECK(!missing.loadFromFile(joinPath("does_not_exist_manifest.json"), &fileError));
    CHECK(!fileError.empty());
  }

  // --- Malformed JSON, trailing data, duplicate keys, missing schema.
  expectManifestRejected("", "empty input");
  expectManifestRejected("{ \"schema\": ", "truncated JSON");
  expectManifestRejected(minimalManifestJson() + " {}", "trailing data");
  expectManifestRejectedAfter("\"schema\": \"dgps4.audio_cue_manifest/v1\",",
                              "\"schema\": \"dgps4.audio_cue_manifest/v1\", "
                              "\"schema\": \"dgps4.audio_cue_manifest/v1\",",
                              "duplicate key");
  expectManifestRejectedAfter("\"schema\": \"dgps4.audio_cue_manifest/v1\",", "",
                              "missing schema");
  expectManifestRejectedAfter("\"schema\": \"dgps4.audio_cue_manifest/v1\"",
                              "\"schema\": \"dgps4.audio_cue_manifest/v2\"",
                              "wrong schema");
  expectManifestRejectedAfter("\"schema\"", "\"not_schema\"", "missing schema key");
  expectManifestRejectedAfter("\"summary\"", "\"summaryX\"", "missing summary");
  expectManifestRejectedAfter("\"assets\"", "\"assetsX\"", "missing assets");
  expectManifestRejectedAfter("\"cues\"", "\"cuesX\"", "missing cues");
  expectManifestRejectedAfter("\"mix\"", "\"mixX\"", "missing mix");

  // --- Summary / mix validation (hardened numeric checks).
  expectManifestRejectedAfter("\"b12_assets\": 5", "\"b12_assets\": 5.5",
                              "non-integer summary count");
  expectManifestRejectedAfter("\"waves\": 4", "\"waves\": \"4\"", "string summary count");
  expectManifestRejectedAfter("\"sample_rate\": 48000", "\"sample_rate\": 0",
                              "zero sample rate");
  expectManifestRejectedAfter("\"sample_rate\": 48000", "\"sample_rate\": 48000.5",
                              "fractional sample rate");
  expectManifestRejectedAfter("\"channels\": 2", "\"channels\": 3", "channels must be 1 or 2");
  expectManifestRejectedAfter("\"channels\": 2", "\"channels\": 2.5",
                              "fractional channels");
  expectManifestRejectedAfter("\"bgm_fade_in_ms\": 100.0", "\"bgm_fade_in_ms\": -1.0",
                              "negative fade-in");
  expectManifestRejectedAfter("\"bgm_crossfade_ms\": 400.0", "\"bgm_crossfade_ms\": \"x\"",
                              "string crossfade");
  expectManifestRejectedAfter("\"fade_quantum_frames\": 64", "\"fade_quantum_frames\": 0",
                              "zero quantum");
  expectManifestRejectedAfter("\"se_pool_size\": 4", "\"se_pool_size\": -1",
                              "negative pool size");
  expectManifestRejectedAfter("\"se_pool_max_per_cue\": 2", "\"se_pool_max_per_cue\": 1.5",
                              "fractional pool limit");
  expectManifestRejectedAfter("\"voice_slots\": 2", "\"voice_slots\": 0", "zero voice slots");
  expectManifestRejectedAfter("\"buses\": {\"Master\": 1.0", "\"buses\": {\"Master\": \"x\"",
                              "non-number bus gain");
  expectManifestRejectedAfter("\"bgm_slots\": [\"A\", \"B\"]", "\"bgm_slots\": \"AB\"",
                              "non-array bgm slots");
  expectManifestRejectedAfter("\"attack_ms\": 50.0", "\"attack_ms\": -1.0",
                              "negative duck attack");
  expectManifestRejectedAfter("\"release_ms\": 250.0", "\"release_ms\": -1.0",
                              "negative duck release");
  expectManifestRejectedAfter("\"priority\": 30", "\"priority\": 3.5",
                              "fractional duck priority");
  expectManifestRejectedAfter("\"gain\": 0.398", "\"gain\": \"loud\"",
                              "string duck gain");

  // --- Asset table validation.
  expectManifestRejectedAfter("\"se/Shot\": {\"cat\": \"se\"",
                              "\"seShot\": {\"cat\": \"se\"", "invalid asset id without slash");
  expectManifestRejectedAfter("\"cat\": \"se\", \"fam\": \"test_se\", \"prio\": \"P1\"",
                              "\"cat\": \"sfx\", \"fam\": \"test_se\", \"prio\": \"P1\"",
                              "unsupported asset category");
  expectManifestRejectedAfter("\"prio\": \"P1\"", "\"prio\": 1", "non-string priority");
  expectManifestRejectedAfter("\"flags\": [\"loop\"]", "\"flags\": \"loop\"",
                              "non-array flags");

  // --- Cue reference validation (SC and CS, direct and nested).
  expectManifestRejectedAfter("\"variants\": [\"se/LoopSe\"]",
                              "\"variants\": [\"se/MissingAsset\"]",
                              "SC unknown variant asset");
  expectManifestRejectedAfter("\"variants\": [\"se/LoopSe\"]", "\"variants\": []",
                              "SC empty variants");
  expectManifestRejectedAfter("\"mode\": \"single\",\n      \"variants\": [\"se/LoopSe\"]",
                              "\"mode\": 1,\n      \"variants\": [\"se/LoopSe\"]",
                              "SC non-string mode");
  expectManifestRejectedAfter(
      "\"cues\": {\n    \"SC_LoopSe\"",
      "\"cues\": {\n    \"CS_BadRef\": {\"src\": \"CS\", \"cat\": \"se\", "
      "\"refs\": {\"bgm\": [], \"se\": [\"se/Nope\"], \"me\": [], \"voice\": []}},\n"
      "    \"SC_LoopSe\"",
      "CS unknown direct asset ref");
  expectManifestRejectedAfter(
      "\"cues\": {\n    \"SC_LoopSe\"",
      "\"cues\": {\n    \"CS_BadNested\": {\"src\": \"CS\", \"cat\": \"mixed\", "
      "\"refs\": {\"bgm\": [], \"se\": [], \"me\": [], \"voice\": []}, "
      "\"cues\": [\"SC_DoesNotExist\"]},\n    \"SC_LoopSe\"",
      "CS unknown nested SoundCue");
  expectManifestRejectedAfter(
      "\"cues\": {\n    \"SC_LoopSe\"",
      "\"cues\": {\n    \"CS_PointsAtCS\": {\"src\": \"CS\", \"cat\": \"mixed\", "
      "\"refs\": {\"bgm\": [], \"se\": [], \"me\": [], \"voice\": []}, "
      "\"cues\": [\"CS_PointsAtCS\"]},\n    \"SC_LoopSe\"",
      "CS nested ref is not an SC SoundCue");
  expectManifestRejectedAfter("\"src\": \"SC\", \"cat\": \"se\", \"bus\": \"SFX\", \"mode\": \"single\"",
                              "\"src\": \"XX\", \"cat\": \"se\", \"bus\": \"SFX\", \"mode\": \"single\"",
                              "unsupported cue source");
  expectManifestRejectedAfter(
      "\"cues\": {\n    \"SC_LoopSe\"",
      "\"cues\": {\n    \"CS_MissingRefs\": {\"src\": \"CS\", \"cat\": \"se\"},\n"
      "    \"SC_LoopSe\"",
      "CS missing refs object");
  expectManifestRejectedAfter("\"controls\": {}", "\"controls\": []", "controls must be object");
}

// ---------------------------------------------------------------------------
// Test registry
// ---------------------------------------------------------------------------

struct TestCase {
  const char* name;
  void (*function)();
};

const TestCase kTests[] = {
    {"manifest_load_and_summary", testManifestSummaryAndCoverage},
    {"sc_and_cs_cue_mapping", testScCueMapping},
    {"controller_lookup_and_resolution", testControllerLookupAndResolution},
    {"sc_variant_selection", testScVariantSelection},
    {"bgm_fade_and_slots", testBgmFadeAndSlots},
    {"bgm_loop_once_and_stops", testBgmLoopOnceAndStops},
    {"block_split_invariance_and_int16", testBlockSplitInvarianceAndInt16},
    {"render_callback_and_wav_backend", testRenderCallbackAndWavBackend},
    {"se_lifecycle_and_stops", testSeLifecycleAndStops},
    {"se_per_cue_limit_and_pool_steal", testSePerCueLimitAndPoolSteal},
    {"voice_queue_and_promotion", testVoiceQueueAndPromotion},
    {"voice_fade_stop_and_duck_release", testVoiceFadeStopAndDuckRelease},
    {"duck_gain_overrides", testDuckGainOverrides},
    {"manual_duck_triggers", testManualDuckTriggers},
    {"mixing_bus_gains_and_pan", testMixingBusGainsAndPan},
    {"name_helpers_and_provider", testNameHelpersAndProvider},
    {"minimal_manifest_and_validation", testMinimalManifestAndValidation},
};

int failedTests = 0;

} // namespace

int main(int argc, char** argv) {
  for (int i = 1; i < argc; ++i) {
    const std::string arg = argv[i];
    if (arg == "--out-dir" && i + 1 < argc) {
      gOutDir = argv[++i];
    } else if (arg == "--manifest" && i + 1 < argc) {
      gManifestOverride = argv[++i];
    } else if (arg == "--help") {
      std::cout << "usage: dg_audio_cue_tests [--out-dir <dir>] [--manifest <path>]\n";
      return 0;
    }
  }
  std::error_code ec;
  std::filesystem::create_directories(gOutDir, ec);
  if (ec) {
    std::cout << "failed to create output directory '" << gOutDir << "': " << ec.message() << "\n";
    return 2;
  }
  std::cout << "dg_audio_cue_tests output dir: " << gOutDir << "\n";

  const std::string manifestPath = findManifestPath();
  std::string manifestError;
  if (manifestPath.empty()) {
    std::cout << "FATAL: audio_cue_manifest.json not found (set DG_AUDIO_CUE_MANIFEST_PATH)\n";
    return 2;
  }
  if (!loadManifestFile(manifestPath, gManifest, &manifestError)) {
    std::cout << "FATAL: failed to load manifest '" << manifestPath << "': " << manifestError
              << "\n";
    return 2;
  }
  gManifestLoaded = true;
  std::cout << "Manifest: " << manifestPath << " (" << gManifest.assets().size()
            << " assets, " << gManifest.cues().size() << " cues)\n";

  for (const TestCase& test : kTests) {
    const int checksBefore = gChecks;
    const int failuresBefore = gFailures;
    std::cout << "[ RUN      ] " << test.name << "\n";
    test.function();
    const int testChecks = gChecks - checksBefore;
    if (gFailures == failuresBefore) {
      std::cout << "[       OK ] " << test.name << " (" << testChecks << " checks)\n";
    } else {
      ++failedTests;
      std::cout << "[  FAILED  ] " << test.name << " (" << (gFailures - failuresBefore)
                << " failures / " << testChecks << " checks)\n";
    }
  }

  const int testCount = static_cast<int>(sizeof(kTests) / sizeof(kTests[0]));
  std::cout << "\nSummary: " << (testCount - failedTests) << "/" << testCount
            << " tests passed, " << gChecks << " checks, " << gFailures << " failures\n";
  return failedTests == 0 ? 0 : 1;
}
