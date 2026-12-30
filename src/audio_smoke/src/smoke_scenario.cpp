#include "dg/audio_smoke/smoke_scenario.hpp"

#include "smoke_internal.hpp"

#include "dg/audio/audio_clip.hpp"
#include "dg/audio/audio_stream.hpp"
#include "dg/audio/audio_types.hpp"
#include "dg/audio/cue_controller.hpp"
#include "dg/audio/cue_manifest.hpp"
#include "dg/audio/ps4_audio_out_backend.hpp"
#include "dg/audio/wav_io.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <exception>
#include <memory>
#include <string>
#include <utility>
#include <vector>

namespace dg::audio::smoke {

namespace {

constexpr uint64_t kScenarioRandomSeed = 0x6441ULL;
constexpr uint64_t kExpectedTotalAssetBytes = 11993804ULL;  // sum of the 5 staged WAV sizes
constexpr double kPi = 3.14159265358979323846;

void setError(std::string* error, const std::string& message) {
  if (error != nullptr) {
    *error = message;
  }
}

std::string joinIssues(const std::vector<std::string>& issues) {
  std::string out;
  for (size_t i = 0; i < issues.size(); ++i) {
    if (i != 0) {
      out += "; ";
    }
    out += issues[i];
  }
  return out;
}

uint64_t fileSizeBytes(const std::string& path, bool* ok) {
  *ok = false;
  std::FILE* file = std::fopen(path.c_str(), "rb");
  if (file == nullptr) {
    return 0;
  }
  if (std::fseek(file, 0, SEEK_END) != 0) {
    std::fclose(file);
    return 0;
  }
  const long size = std::ftell(file);
  std::fclose(file);
  if (size < 0) {
    return 0;
  }
  *ok = true;
  return static_cast<uint64_t>(size);
}

bool tsvTableLoadable(const SmokePaths& paths, SmokeAssetTable* table, std::string* error) {
  const std::string tsvPath = joinAssetPath(paths.assetsDir, "audio_smoke_assets.tsv");
  return table->loadFromTsv(tsvPath, error);
}

}  // namespace

// ---------------------------------------------------------------------------
// Clock probe / FNV-1a hash
// ---------------------------------------------------------------------------

void SmokeClockProbe::reset() noexcept {
  frames.store(0, std::memory_order_relaxed);
  blocks.store(0, std::memory_order_relaxed);
  lastSampleRate.store(0, std::memory_order_relaxed);
  firstBlockFrames.store(0, std::memory_order_relaxed);
}

void SmokeClockProbe::bridge(void* user, uint32_t sampleRate, uint64_t framesThisBlock) noexcept {
  auto* probe = static_cast<SmokeClockProbe*>(user);
  if (probe == nullptr) {
    return;
  }
  probe->frames.fetch_add(framesThisBlock, std::memory_order_relaxed);
  const uint64_t priorBlocks = probe->blocks.fetch_add(1, std::memory_order_relaxed);
  if (priorBlocks == 0) {
    uint64_t expected = 0;
    probe->firstBlockFrames.compare_exchange_strong(expected, framesThisBlock,
                                                    std::memory_order_relaxed);
  }
  probe->lastSampleRate.store(sampleRate, std::memory_order_relaxed);
}

void Fnv1a64::update(const void* data, size_t bytes) noexcept {
  const auto* p = static_cast<const unsigned char*>(data);
  uint64_t hash = hash_;
  for (size_t i = 0; i < bytes; ++i) {
    hash ^= static_cast<uint64_t>(p[i]);
    hash *= kPrime;
  }
  hash_ = hash;
}

void Fnv1a64::updateS16Stereo(const int16_t* samples, size_t sampleCount) noexcept {
  // Little-endian S16 byte stream (low byte first), independent of host
  // endianness and matching the device buffer layout consumed on the host.
  uint64_t hash = hash_;
  for (size_t i = 0; i < sampleCount; ++i) {
    const uint16_t raw = static_cast<uint16_t>(samples[i]);
    hash ^= static_cast<uint64_t>(raw & 0xFFu);
    hash *= kPrime;
    hash ^= static_cast<uint64_t>((raw >> 8) & 0xFFu);
    hash *= kPrime;
  }
  hash_ = hash;
}

// ---------------------------------------------------------------------------
// Synthetic provider (host selftest / metadata-only fallback only)
// ---------------------------------------------------------------------------

namespace internal {

namespace {

std::vector<float> makeStereoSine(uint64_t frames, double freqLeft, double freqRight, double amp) {
  std::vector<float> samples(static_cast<size_t>(frames) * 2);
  for (uint64_t i = 0; i < frames; ++i) {
    const double t = static_cast<double>(i) / 48000.0;
    samples[static_cast<size_t>(i) * 2] =
        static_cast<float>(amp * std::sin(2.0 * kPi * freqLeft * t));
    samples[static_cast<size_t>(i) * 2 + 1] =
        static_cast<float>(amp * std::sin(2.0 * kPi * freqRight * t));
  }
  return samples;
}

std::vector<float> makeMonoSine(uint64_t frames, double freq, double amp) {
  std::vector<float> samples(static_cast<size_t>(frames));
  for (uint64_t i = 0; i < frames; ++i) {
    const double t = static_cast<double>(i) / 48000.0;
    samples[static_cast<size_t>(i)] = static_cast<float>(amp * std::sin(2.0 * kPi * freq * t));
  }
  return samples;
}

}  // namespace

std::shared_ptr<const AudioClip> SyntheticAssetProvider::buildClip(const std::string& assetId) {
  lastError_.clear();
  try {
    if (assetId == kSmokeBgmAsset) {
      // 4.0 s stereo BGM: louder than kLoudPeakThreshold after the 0.8 BGM volume.
      return std::make_shared<AudioClip>(makeStereoSine(192000, 440.0, 660.0, 0.35), 48000, 2);
    }
    if (assetId == kSmokeSeLoopAsset) {
      // 12,000 frames (0.25 s), matching the real ClickButton loop length:
      // 8,000 frames of stereo tone followed by 4,000 frames of exact silence
      // so a BGM-muted block inside the loop is quiet (peak <= 64) while the
      // full BGM+SE mix is always above kLoudPeakThreshold.
      std::vector<float> samples = makeStereoSine(8000, 1000.0, 1250.0, 0.4);
      samples.resize(static_cast<size_t>(12000) * 2, 0.0f);
      return std::make_shared<AudioClip>(std::move(samples), 48000, 2);
    }
    if (assetId == kSmokeSeOneShotAsset) {
      return std::make_shared<AudioClip>(makeStereoSine(8000, 1500.0, 1800.0, 0.3), 48000, 2);
    }
    if (assetId == kSmokeVoicePrimaryAsset) {
      return std::make_shared<AudioClip>(makeMonoSine(27008, 220.0, 0.25), 48000, 1);
    }
    if (assetId == kSmokeVoiceQueuedAsset) {
      return std::make_shared<AudioClip>(makeMonoSine(80128, 330.0, 0.25), 48000, 1);
    }
    lastError_ = "unknown synthetic asset: " + assetId;
  } catch (const std::exception& exc) {
    lastError_ = std::string("cannot build synthetic clip for ") + assetId + ": " + exc.what();
  }
  ++clipFailures_;
  return nullptr;
}

std::shared_ptr<const AudioClip> SyntheticAssetProvider::loadClip(const std::string& assetId) {
  const auto it = clips_.find(assetId);
  if (it != clips_.end()) {
    return it->second;
  }
  const std::shared_ptr<const AudioClip> clip = buildClip(assetId);
  if (!clip) {
    return nullptr;
  }
  ++wavReads_;
  clips_[assetId] = clip;
  return clip;
}

std::shared_ptr<AudioStream> SyntheticAssetProvider::openStream(const std::string& assetId) {
  const std::shared_ptr<const AudioClip> clip = loadClip(assetId);
  if (!clip) {
    return nullptr;
  }
  ++streamOpens_;
  return std::make_shared<MemoryAudioStream>(clip);
}

}  // namespace internal

// ---------------------------------------------------------------------------
// Manifest / staged asset table contracts
// ---------------------------------------------------------------------------

bool checkSmokeManifest(const CueManifest& manifest, std::string* error) {
  std::vector<std::string> issues;
  const CueManifestSummary& summary = manifest.summary();
  const MixConfig& mix = manifest.mix();

  if (summary.waves != 890) {
    issues.push_back("summary.waves=" + std::to_string(summary.waves) + " expected 890");
  }
  if (summary.soundCues != 5) {
    issues.push_back("summary.soundCues=" + std::to_string(summary.soundCues) + " expected 5");
  }
  if (summary.scCues != 5) {
    issues.push_back("summary.scCues=" + std::to_string(summary.scCues) + " expected 5");
  }
  if (summary.csCues != 95) {
    issues.push_back("summary.csCues=" + std::to_string(summary.csCues) + " expected 95");
  }
  if (summary.totalCues != 100) {
    issues.push_back("summary.totalCues=" + std::to_string(summary.totalCues) + " expected 100");
  }
  const auto categoryCount = [&summary](const char* name) -> uint64_t {
    const auto it = summary.wavesByCategory.find(name);
    return it == summary.wavesByCategory.end() ? 0 : it->second;
  };
  if (categoryCount("bgm") != 31) issues.push_back("wavesByCategory.bgm=" + std::to_string(categoryCount("bgm")) + " expected 31");
  if (categoryCount("me") != 6) issues.push_back("wavesByCategory.me=" + std::to_string(categoryCount("me")) + " expected 6");
  if (categoryCount("se") != 144) issues.push_back("wavesByCategory.se=" + std::to_string(categoryCount("se")) + " expected 144");
  if (categoryCount("voice") != 709) issues.push_back("wavesByCategory.voice=" + std::to_string(categoryCount("voice")) + " expected 709");

  if (mix.sampleRate != 48000) issues.push_back("mix.sampleRate=" + std::to_string(mix.sampleRate) + " expected 48000");
  if (mix.channels != 2) issues.push_back("mix.channels=" + std::to_string(mix.channels) + " expected 2");
  if (mix.fadeQuantumFrames != 64) issues.push_back("mix.fadeQuantumFrames=" + std::to_string(mix.fadeQuantumFrames) + " expected 64");
  if (mix.sePoolSize != 16) issues.push_back("mix.sePoolSize=" + std::to_string(mix.sePoolSize) + " expected 16");
  if (mix.sePoolMaxSize != 24) issues.push_back("mix.sePoolMaxSize=" + std::to_string(mix.sePoolMaxSize) + " expected 24");
  if (mix.sePoolMaxPerCue != 4) issues.push_back("mix.sePoolMaxPerCue=" + std::to_string(mix.sePoolMaxPerCue) + " expected 4");
  if (mix.voiceSlots != 2) issues.push_back("mix.voiceSlots=" + std::to_string(mix.voiceSlots) + " expected 2");
  if (mix.bgmSlots.size() != 2) issues.push_back("mix.bgmSlots.size=" + std::to_string(mix.bgmSlots.size()) + " expected 2");
  if (mix.bgmFadeInMs != 100.0f) issues.push_back("mix.bgmFadeInMs=" + std::to_string(mix.bgmFadeInMs) + " expected 100");
  if (mix.bgmCrossfadeMs != 400.0f) issues.push_back("mix.bgmCrossfadeMs=" + std::to_string(mix.bgmCrossfadeMs) + " expected 400");

  const DuckRuleConfig* voiceRule = nullptr;
  for (const DuckRuleConfig& rule : mix.ducking) {
    if (rule.id == "voice_active") {
      voiceRule = &rule;
      break;
    }
  }
  if (voiceRule == nullptr) {
    issues.push_back("mix.ducking missing voice_active rule");
  } else {
    if (voiceRule->trigger != "voice_active") issues.push_back("duck.trigger=" + voiceRule->trigger + " expected voice_active");
    if (voiceRule->target != "BGM") issues.push_back("duck.target=" + voiceRule->target + " expected BGM");
    if (std::fabs(voiceRule->gain - 0.398f) > 1e-4f) issues.push_back("duck.gain=" + std::to_string(voiceRule->gain) + " expected 0.398");
    if (std::fabs(voiceRule->attackMs - 50.0f) > 1e-3f) issues.push_back("duck.attackMs=" + std::to_string(voiceRule->attackMs) + " expected 50");
    if (std::fabs(voiceRule->releaseMs - 250.0f) > 1e-3f) issues.push_back("duck.releaseMs=" + std::to_string(voiceRule->releaseMs) + " expected 250");
    if (voiceRule->priority != 30) issues.push_back("duck.priority=" + std::to_string(voiceRule->priority) + " expected 30");
  }

  const auto checkAsset = [&](const char* id, const char* category, bool defaultLoop,
                              const char* priority, int priorityScore, const char* confidence,
                              const char* bus) {
    const CueAssetInfo* info = manifest.findAsset(id);
    if (info == nullptr) {
      issues.push_back(std::string("missing asset ") + id);
      return;
    }
    const std::string where = std::string("asset ") + id + ": ";
    if (info->category != category) issues.push_back(where + "category=" + info->category + " expected " + category);
    if (info->defaultLoop != defaultLoop) issues.push_back(where + "defaultLoop=" + (info->defaultLoop ? "1" : "0") + " expected " + (defaultLoop ? "1" : "0"));
    if (info->priority != priority) issues.push_back(where + "priority=" + info->priority + " expected " + priority);
    if (info->priorityScore != priorityScore) issues.push_back(where + "priorityScore=" + std::to_string(info->priorityScore) + " expected " + std::to_string(priorityScore));
    if (info->confidence != confidence) issues.push_back(where + "confidence=" + info->confidence + " expected " + confidence);
    if (info->bus != bus) issues.push_back(where + "bus=" + info->bus + " expected " + bus);
  };
  checkAsset(kSmokeBgmAsset, "bgm", true, "P0", 3, "high", "BGM");
  checkAsset(kSmokeSeLoopAsset, "se", false, "P0", 3, "high", "SFX");
  checkAsset(kSmokeSeOneShotAsset, "se", false, "P1", 2, "none", "SFX");
  checkAsset(kSmokeVoicePrimaryAsset, "voice", false, "P2", 1, "medium", "Voice");
  checkAsset(kSmokeVoiceQueuedAsset, "voice", false, "P2", 1, "medium", "Voice");

  const auto checkCueRef = [&](const char* cue, const char* assetId) {
    if (manifest.findCue(cue) == nullptr) {
      issues.push_back(std::string("missing cue ") + cue);
      return;
    }
    const std::vector<std::string> resolved = manifest.resolveCueAssets(cue);
    if (std::find(resolved.begin(), resolved.end(), assetId) == resolved.end()) {
      issues.push_back(std::string("cue ") + cue + " does not reference " + assetId);
    }
  };
  checkCueRef(kSmokeCueBgmReference, kSmokeBgmAsset);
  checkCueRef("CS_Search_FamTalk_Normal", kSmokeBgmAsset);
  checkCueRef("CS_EVENT_000_01", kSmokeBgmAsset);
  checkCueRef(kSmokeCueVoicePrimaryReference, kSmokeVoicePrimaryAsset);
  checkCueRef(kSmokeCueVoiceQueuedReference, kSmokeVoiceQueuedAsset);

  setError(error, joinIssues(issues));
  return issues.empty();
}

bool checkSmokeAssetTable(const SmokeAssetTable& table, std::string* error) {
  std::vector<std::string> issues;
  struct Expected {
    const char* assetId;
    const char* wavPath;
    uint64_t frames;
    uint32_t sampleRate;
    uint16_t channels;
    uint64_t bytes;
    const char* sha256;
  };
  static const Expected kExpected[] = {
      {"bgm/bgm150_2", "BGM/bgm150_2.wav", 2924308, 48000, 2, 11697276,
       "8723f376992ea1b0bebd88cf34c8b9b5109ea9e7be9dca925b3c780023a33877"},
      {"se/ClickButton", "SE/ClickButton.wav", 11520, 48000, 2, 46124,
       "76ecda2cb77a142699091a0e148ee1b6ac2796985208d9c7bd1d192863ab3575"},
      {"se/TextNext", "SE/TextNext.wav", 9000, 48000, 2, 36044,
       "0f77d286b0be1183eec4d2a71c4adeddef300cb088f37537d006da730705a14e"},
      {"voice/BATTLE_B-CONFIRM_PHASE000_000", "Voice/BATTLE_B-CONFIRM_PHASE000_000.wav", 27008, 48000, 1,
       54060, "d6d6a07ad1268a8241272ae29adae76b19294d188ceea82f093e48f2ce2f44e7"},
      {"voice/EVE_000_020", "Voice/EVE_000_020.wav", 80128, 48000, 1, 160300,
       "b1b13fbe670f234e821e67de9701ca16be0d2fd48794216ed1bf3f93978ee47c"},
  };
  if (table.size() != kExpectedSmokeAssetCount) {
    issues.push_back("tsv records=" + std::to_string(table.size()) + " expected " +
                     std::to_string(kExpectedSmokeAssetCount));
  }
  uint64_t totalFrames = 0;
  uint64_t totalBytes = 0;
  for (const Expected& e : kExpected) {
    const SmokeAssetRecord* record = table.find(e.assetId);
    if (record == nullptr) {
      issues.push_back(std::string("tsv missing asset ") + e.assetId);
      continue;
    }
    const std::string where = std::string("tsv ") + e.assetId + ": ";
    if (record->wavPath != e.wavPath) issues.push_back(where + "wav_path=" + record->wavPath + " expected " + e.wavPath);
    if (record->frames != e.frames) issues.push_back(where + "frames=" + std::to_string(record->frames) + " expected " + std::to_string(e.frames));
    if (record->sampleRate != e.sampleRate) issues.push_back(where + "sample_rate=" + std::to_string(record->sampleRate) + " expected " + std::to_string(e.sampleRate));
    if (record->channels != e.channels) issues.push_back(where + "channels=" + std::to_string(record->channels) + " expected " + std::to_string(e.channels));
    if (record->bytes != e.bytes) issues.push_back(where + "bytes=" + std::to_string(record->bytes) + " expected " + std::to_string(e.bytes));
    if (record->sha256 != e.sha256) issues.push_back(where + "sha256 mismatch");
    totalFrames += record->frames;
    totalBytes += record->bytes;
  }
  if (totalFrames != kExpectedValidatedFrames) {
    issues.push_back("tsv total frames=" + std::to_string(totalFrames) + " expected " +
                     std::to_string(kExpectedValidatedFrames));
  }
  if (totalBytes != kExpectedTotalAssetBytes) {
    issues.push_back("tsv total bytes=" + std::to_string(totalBytes) + " expected " +
                     std::to_string(kExpectedTotalAssetBytes));
  }
  setError(error, joinIssues(issues));
  return issues.empty();
}

// ---------------------------------------------------------------------------
// Scenario setup / reference render
// ---------------------------------------------------------------------------

bool setupCueScenario(CueController& controller, ScenarioSetup* out, std::string* error) {
  ScenarioSetup setup;
  if (!controller.isLoaded()) {
    setError(error, "CueController is not loaded");
    return false;
  }
  std::vector<std::string> issues;

  {
    PlayOptions opts;
    opts.loop = LoopMode::ForceLoop;
    opts.volume = 0.8f;
    opts.fadeInMs = 50.0f;
    opts.fadeOutMs = 100.0f;
    opts.slot = BgmSlot::A;
    const PlayResult r = controller.playBgm(kSmokeBgmAsset, opts);
    setup.bgmStarted = r.ok();
    setup.bgmPlaybackId = r.playbackId;
    if (!r.ok()) {
      issues.push_back(std::string("playBgm(") + kSmokeBgmAsset + "): " + cueStatusName(r.status));
    } else {
      if (r.resolvedAssetId != kSmokeBgmAsset) {
        issues.push_back("playBgm resolved asset mismatch: " + r.resolvedAssetId);
      }
      if (r.slot != BgmSlot::A) {
        issues.push_back(std::string("playBgm slot mismatch: ") + bgmSlotName(r.slot));
      }
    }
  }
  {
    PlayOptions opts;
    opts.loop = LoopMode::ForceLoop;
    opts.volume = 0.7f;
    const PlayResult r = controller.playSe(kSmokeSeLoopAsset, opts);
    setup.seLoopStarted = r.ok();
    setup.seLoopPlaybackId = r.playbackId;
    if (!r.ok()) {
      issues.push_back(std::string("playSe(") + kSmokeSeLoopAsset + "): " + cueStatusName(r.status));
    } else if (r.resolvedAssetId != kSmokeSeLoopAsset) {
      issues.push_back("playSe loop resolved asset mismatch: " + r.resolvedAssetId);
    }
  }
  {
    PlayOptions opts;
    opts.loop = LoopMode::Once;
    opts.volume = 0.9f;
    const PlayResult r = controller.playSe(kSmokeSeOneShotAsset, opts);
    setup.seOneShotStarted = r.ok();
    setup.seOneShotPlaybackId = r.playbackId;
    if (!r.ok()) {
      issues.push_back(std::string("playSe(") + kSmokeSeOneShotAsset + "): " + cueStatusName(r.status));
    } else if (r.resolvedAssetId != kSmokeSeOneShotAsset) {
      issues.push_back("playSe one-shot resolved asset mismatch: " + r.resolvedAssetId);
    }
  }
  {
    PlayOptions opts;
    opts.loop = LoopMode::Once;
    opts.volume = 1.0f;
    const PlayResult r = controller.playVoice(kSmokeVoicePrimaryAsset, opts);
    setup.voicePrimaryStarted = r.ok();
    setup.voicePrimaryPlaybackId = r.playbackId;
    if (!r.ok()) {
      issues.push_back(std::string("playVoice(") + kSmokeVoicePrimaryAsset + "): " + cueStatusName(r.status));
    } else if (r.resolvedAssetId != kSmokeVoicePrimaryAsset) {
      issues.push_back("playVoice primary resolved asset mismatch: " + r.resolvedAssetId);
    }
  }
  {
    PlayOptions opts;
    opts.loop = LoopMode::Once;
    opts.volume = 1.0f;
    const PlayResult r = controller.playVoice(kSmokeVoiceQueuedAsset, opts);
    setup.voiceQueuedStarted = r.ok();
    setup.voiceQueuedPlaybackId = r.playbackId;
    if (!r.ok()) {
      issues.push_back(std::string("playVoice(") + kSmokeVoiceQueuedAsset + "): " + cueStatusName(r.status));
    } else if (r.resolvedAssetId != kSmokeVoiceQueuedAsset) {
      issues.push_back("playVoice queued resolved asset mismatch: " + r.resolvedAssetId);
    }
  }

  if (out != nullptr) {
    *out = setup;
  }
  setError(error, joinIssues(issues));
  return issues.empty();
}

bool computeReferencePcmHash(const SmokePaths& paths, bool synthetic, uint64_t* outHash,
                             uint64_t* outFrames, std::string* error) {
  CueManifest manifest;
  if (!manifest.loadFromFile(paths.manifestPath, error)) {
    return false;
  }
  SmokeAssetTable table;
  std::unique_ptr<WavAssetProvider> wavProvider;
  std::unique_ptr<internal::SyntheticAssetProvider> syntheticProvider;
  CueAssetProvider* provider = nullptr;
  if (synthetic) {
    syntheticProvider = std::make_unique<internal::SyntheticAssetProvider>();
    provider = syntheticProvider.get();
  } else {
    if (!tsvTableLoadable(paths, &table, error)) {
      return false;
    }
    wavProvider = std::make_unique<WavAssetProvider>(table, joinAssetPath(paths.assetsDir, "wav"));
    provider = wavProvider.get();
  }

  CueController controller(manifest, provider);
  if (!controller.isLoaded()) {
    setError(error, "reference controller failed to initialize");
    return false;
  }
  controller.setRandomSeed(kScenarioRandomSeed);
  std::string setupError;
  if (!setupCueScenario(controller, nullptr, &setupError)) {
    setError(error, "reference scenario setup failed: " + setupError);
    return false;
  }
  if (!synthetic) {
    if (wavProvider->clipFailures() != 0) {
      setError(error, "reference WAV provider failure: " + wavProvider->lastError());
      return false;
    }
  }

  std::vector<float> block(kSmokeBlockFrames * kSmokeChannels);
  std::vector<int16_t> pcm(kSmokeBlockFrames * kSmokeChannels);
  Fnv1a64 hash;
  for (uint64_t b = 0; b < kHashWindowBlocks; ++b) {
    controller.renderFloat(block.data(), kSmokeBlockFrames);
    convertFloatToPcm16(block.data(), pcm.data(), kSmokeBlockFrames * kSmokeChannels);
    hash.updateS16Stereo(pcm.data(), kSmokeBlockFrames * kSmokeChannels);
  }
  if (outHash != nullptr) {
    *outHash = hash.value();
  }
  if (outFrames != nullptr) {
    *outFrames = kHashWindowFrames;
  }
  return true;
}

bool smokeRealAssetsAvailable(const SmokePaths& paths, std::string* detail) {
  SmokeAssetTable table;
  std::string tableError;
  if (!tsvTableLoadable(paths, &table, &tableError)) {
    setError(detail, tableError);
    return false;
  }
  std::string contractError;
  if (!checkSmokeAssetTable(table, &contractError)) {
    setError(detail, contractError);
    return false;
  }
  for (const SmokeAssetRecord& record : table.records()) {
    const std::string wavPath = joinAssetPath(joinAssetPath(paths.assetsDir, "wav"), record.wavPath);
    bool ok = false;
    const uint64_t size = fileSizeBytes(wavPath, &ok);
    if (!ok) {
      setError(detail, "missing staged WAV " + wavPath);
      return false;
    }
    if (size != record.bytes) {
      setError(detail, "staged WAV size mismatch " + wavPath + ": got " + std::to_string(size) +
                           " bytes, table expects " + std::to_string(record.bytes));
      return false;
    }
  }
  if (detail != nullptr) {
    detail->clear();
  }
  return true;
}

}  // namespace dg::audio::smoke
