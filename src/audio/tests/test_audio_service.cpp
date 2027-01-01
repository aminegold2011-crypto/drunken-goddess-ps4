// Host offline-render tests for the r20 runtime audio service.
//
// Covers:
//   * committed real metadata: 890-entry AudioCatalog built from the x02 audio
//     fragment + g05 cue manifest, and AudioService init against it;
//   * catalog loader/validator rejection paths (schema, summary, coverage);
//   * AssetRegistryCueAssetProvider: ondemand/stream decoding, chunked stream
//     reads/rewinds, failure classification counters, LRU clip cache limits;
//   * AudioService init/config/shutdown validation and uninitialized behavior;
//   * command ring -> audio-thread pump -> CueController -> Mixer -> master
//     volume offline rendering for SE/ME/BGM/Voice, fades, crossfade, pause,
//     ducking, sound classes, bus gains/mutes, pool/voice limits and events;
//   * command/result/event ring saturation and invalid-argument rejection;
//   * renderInt16 equivalence, renderCallback adapter, preload helpers;
//   * Ps4AudioRuntime::openWithCallback host integration via the fake device;
//   * a threaded command/result smoke test of the SPSC contract.
//
// Synthetic PCM assets + packs are generated into a build directory by
// tests/audio/make_audio_service_fixture.py using the real manifest/catalog
// tools. No original game media is read or required. Host-only.

#if defined(__ORBIS__)
#error "test_audio_service.cpp is a host-only test; do not compile for PS4"
#endif

#include "assets/asset_registry.h"
#include "dg/audio/asset_registry_audio_provider.hpp"
#include "dg/audio/audio_catalog.hpp"
#include "dg/audio/audio_clip.hpp"
#include "dg/audio/audio_service.hpp"
#include "dg/audio/audio_stream.hpp"
#include "dg/audio/audio_types.hpp"
#include "dg/audio/cue_controller.hpp"
#include "dg/audio/cue_manifest.hpp"
#include "dg/audio/ps4_audio_out_backend.hpp"
#include "dg/audio/ps4_audio_runtime.hpp"

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <memory>
#include <set>
#include <sstream>
#include <string>
#include <thread>
#include <utility>
#include <vector>

#ifdef DG_AUDIO_SERVICE_FIXTURE_DIR
static const char* const kDefaultFixtureDir = DG_AUDIO_SERVICE_FIXTURE_DIR;
#else
static const char* const kDefaultFixtureDir = "build/src/audio/audio_service_fixture";
#endif
#ifdef DG_AUDIO_CUE_MANIFEST_PATH
static const char* const kRealManifestPath = DG_AUDIO_CUE_MANIFEST_PATH;
#else
static const char* const kRealManifestPath = "data/audio/audio_cue_manifest.json";
#endif
#ifdef DG_AUDIO_CATALOG_PATH
static const char* const kRealCatalogPath = DG_AUDIO_CATALOG_PATH;
#else
static const char* const kRealCatalogPath = "data/audio/audio_catalog.json";
#endif

namespace {

using namespace dg::audio;
using dg::assets::AssetRegistry;
using dg::audio::AssetRegistryAudioProviderStats;
using dg::assets::AssetEntry;
using dg::assets::AssetCategory;
using dg::assets::Status;

constexpr double kPi = 3.14159265358979323846;
constexpr double kCenterGain = 0.70710678118654752440; // cos(pi/4)
constexpr size_t kBlock = 64;                           // controller quantum
constexpr float kMasterMax = 4.0f;

int gChecks = 0;
int gFailures = 0;
std::string gFixtureDir = kDefaultFixtureDir;
std::unique_ptr<AssetRegistry> gRegistry;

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
    message << actualExpr << " = " << std::setprecision(12) << actual << ", " << expectedExpr
            << " = " << expected << ", |diff| = " << diff << " > " << epsilon;
    failMessage(file, line, message.str());
  }
}

void checkBufRange(const std::vector<float>& buf, size_t frameBegin, size_t frameEnd,
                   double expectedL, double expectedR, double epsilon, const char* label,
                   const char* file, int line) {
  ++gChecks;
  if (frameEnd * 2 > buf.size() || frameBegin > frameEnd) {
    failMessage(file, line, std::string(label) + ": invalid frame range");
    return;
  }
  double worst = 0.0;
  for (size_t f = frameBegin; f < frameEnd; ++f) {
    worst = std::max(worst, std::fabs(static_cast<double>(buf[f * 2]) - expectedL));
    worst = std::max(worst, std::fabs(static_cast<double>(buf[f * 2 + 1]) - expectedR));
  }
  if (!(worst <= epsilon)) {
    std::ostringstream message;
    message << label << " frames [" << frameBegin << "," << frameEnd
            << ") expected L=" << std::setprecision(12) << expectedL << " R=" << expectedR
            << ", max |diff|=" << worst << " > " << epsilon;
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
#define CHECK_RANGE(buf, f0, f1, l, r, eps) \
  checkBufRange((buf), (f0), (f1), static_cast<double>(l), static_cast<double>(r), \
                static_cast<double>(eps), #buf "[" #f0 ":" #f1 "]", __FILE__, __LINE__)

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

std::string fixturePath(const std::string& name) {
  return (std::filesystem::path(gFixtureDir) / name).string();
}

bool readFileText(const std::string& path, std::string& out) {
  std::ifstream in(path, std::ios::binary);
  if (!in) return false;
  std::ostringstream ss;
  ss << in.rdbuf();
  if (!in.good() && !in.eof()) return false;
  out = ss.str();
  return true;
}

bool replaceOnce(std::string& text, const std::string& from, const std::string& to) {
  const size_t pos = text.find(from);
  if (pos == std::string::npos) return false;
  text.replace(pos, from.size(), to);
  return true;
}

bool mountFixtureRegistry() {
  auto registry = std::make_unique<AssetRegistry>();
  AssetRegistry::MountOptions options;
  options.asset_root = fixturePath("assets");
  options.manifest_name = "manifest.json";
  const Status st = AssetRegistry::mount(options, *registry);
  if (!st.ok()) {
    std::cout << "    fixture registry mount failed: " << st.message << "\n";
    return false;
  }
  gRegistry = std::move(registry);
  return true;
}

AudioServiceConfig fixtureConfig() {
  AudioServiceConfig cfg;
  cfg.manifestPath = fixturePath("audio_cue_manifest.json");
  cfg.catalogPath = fixturePath("audio_catalog.json");
  cfg.registry = gRegistry.get();
  return cfg;
}

// Runs a fixture service and reports init failure clearly.
struct FixtureService {
  AudioService svc;
  bool ok = false;
  std::string error;

  FixtureService() {
    ok = svc.init(fixtureConfig(), &error);
    if (!ok) {
      std::cout << "    fixture service init failed: " << error << "\n";
    }
  }
  explicit FixtureService(const AudioServiceConfig& cfg) {
    ok = svc.init(cfg, &error);
    if (!ok) {
      std::cout << "    custom fixture service init failed: " << error << "\n";
    }
  }
};

void drainResults(AudioService& svc, std::vector<AudioCommandResult>& out) {
  AudioCommandResult r;
  while (svc.pollResult(r)) {
    out.push_back(r);
  }
}

void drainEvents(AudioService& svc, std::vector<AudioServiceEvent>& out) {
  AudioServiceEvent ev;
  while (svc.pollEvent(ev)) {
    out.push_back(ev);
  }
}

// Pumps the command ring (frames == 0) and returns the result for requestId.
// Any other pending results are discarded; use only when a single command is
// outstanding (ring saturation tests poll manually).
AudioCommandResult commitAudio(AudioService& svc, AudioRequestId requestId,
                               std::vector<AudioServiceEvent>* eventsOut = nullptr) {
  svc.render(nullptr, 0);
  AudioCommandResult found{};
  bool got = false;
  AudioCommandResult r;
  while (svc.pollResult(r)) {
    if (r.requestId == requestId) {
      found = r;
      got = true;
    }
  }
  if (!got) {
    std::cout << "    commitAudio: result for request " << requestId << " not found\n";
  }
  if (eventsOut != nullptr) {
    drainEvents(svc, *eventsOut);
  } else {
    std::vector<AudioServiceEvent> discard;
    drainEvents(svc, discard);
  }
  return found;
}

const AudioServiceEvent* findEvent(const std::vector<AudioServiceEvent>& events,
                                   CueEventType type, uint64_t playbackId = 0,
                                   bool checkPlaybackId = false) {
  for (const AudioServiceEvent& ev : events) {
    if (ev.type != type) continue;
    if (checkPlaybackId && ev.playbackId != playbackId) continue;
    return &ev;
  }
  return nullptr;
}

struct RenderLog {
  std::vector<float> samples;
  std::vector<AudioServiceEvent> events;
};

// Renders totalFrames in blockFrames chunks, appending interleaved output and
// draining service events after every block.
void renderCollect(AudioService& svc, size_t totalFrames, size_t blockFrames, RenderLog& log) {
  log.samples.clear();
  size_t pos = 0;
  while (pos < totalFrames) {
    const size_t n = std::min(blockFrames, totalFrames - pos);
    const size_t oldSize = log.samples.size();
    log.samples.resize(oldSize + n * 2, 0.0f);
    svc.render(log.samples.data() + oldSize, n);
    drainEvents(svc, log.events);
    pos += n;
  }
}

void appendRender(AudioService& svc, size_t totalFrames, size_t blockFrames, RenderLog& log) {
  const size_t base = log.samples.size();
  size_t pos = 0;
  while (pos < totalFrames) {
    const size_t n = std::min(blockFrames, totalFrames - pos);
    log.samples.resize(base + (pos + n) * 2, 0.0f);
    svc.render(log.samples.data() + base + pos * 2, n);
    drainEvents(svc, log.events);
    pos += n;
  }
}

size_t countEventType(const std::vector<AudioServiceEvent>& events, CueEventType type) {
  size_t n = 0;
  for (const AudioServiceEvent& ev : events) {
    if (ev.type == type) ++n;
  }
  return n;
}

// Playable fixture constants.
const double kClickL = static_cast<double>(pcm16ToFloat(16384));
const double kClickR = static_cast<double>(pcm16ToFloat(8192));
const double kMono16384 = static_cast<double>(pcm16ToFloat(16384));
const double kMono8192 = static_cast<double>(pcm16ToFloat(8192));
const double kMono4096 = static_cast<double>(pcm16ToFloat(4096));

// ---------------------------------------------------------------------------
// Suite 1: committed real catalog + cue manifest through AudioService::init
// ---------------------------------------------------------------------------

void suiteRealData() {
  CueManifest manifest;
  std::string err;
  CHECK(manifest.loadFromFile(kRealManifestPath, &err));
  CHECK(err.empty());
  CHECK_EQ_INT(manifest.assets().size(), 890);
  CHECK_EQ_INT(manifest.cues().size(), 100);
  CHECK_EQ_INT(manifest.mix().sampleRate, 48000);
  CHECK_EQ_INT(manifest.mix().channels, 2);
  CHECK_NEAR(manifest.mix().bgmFadeInMs, 100.0f, 0.0);
  CHECK_NEAR(manifest.mix().bgmCrossfadeMs, 400.0f, 0.0);
  CHECK_EQ_INT(manifest.mix().fadeQuantumFrames, 64);
  CHECK_EQ_INT(manifest.mix().sePoolSize, 16);
  CHECK_EQ_INT(manifest.mix().sePoolMaxSize, 24);
  CHECK_EQ_INT(manifest.mix().sePoolMaxPerCue, 4);
  CHECK_EQ_INT(manifest.mix().voiceSlots, 2);
  CHECK_EQ_INT(manifest.mix().bgmSlots.size(), 2);
  if (manifest.mix().bgmSlots.size() == 2) {
    CHECK(manifest.mix().bgmSlots[0] == "A");
    CHECK(manifest.mix().bgmSlots[1] == "B");
  }
  CHECK_EQ_INT(manifest.mix().ducking.size(), 1);
  if (manifest.mix().ducking.size() == 1) {
    const DuckRuleConfig& d = manifest.mix().ducking[0];
    CHECK(d.id == "voice_active");
    CHECK(d.trigger == "voice_active");
    CHECK(d.target == "BGM");
    CHECK_NEAR(d.gain, 0.398f, 1e-7);
    CHECK_NEAR(d.attackMs, 50.0f, 0.0);
    CHECK_NEAR(d.releaseMs, 250.0f, 0.0);
    CHECK_EQ_INT(d.priority, 30);
  }
  CHECK_EQ_INT(manifest.soundClassBuses().size(), 4);
  CHECK_EQ_INT(manifest.soundClassBuses().count("SC_Master"), 1);
  CHECK_EQ_INT(manifest.soundClassBuses().count("SC_BGM"), 1);
  CHECK_EQ_INT(manifest.soundClassBuses().count("SC_SE"), 1);
  CHECK_EQ_INT(manifest.soundClassBuses().count("SC_Voice"), 1);
  if (manifest.soundClassBuses().count("SC_Master") == 1) {
    CHECK(manifest.soundClassBuses().at("SC_Master") == "Master");
    CHECK(manifest.soundClassBuses().at("SC_BGM") == "BGM");
    CHECK(manifest.soundClassBuses().at("SC_SE") == "SFX");
    CHECK(manifest.soundClassBuses().at("SC_Voice") == "Voice");
  }
  CHECK_EQ_INT(manifest.summary().waves, 890);
  CHECK_EQ_INT(manifest.summary().totalCues, 100);
  CHECK_EQ_INT(manifest.summary().scCues, 5);
  CHECK_EQ_INT(manifest.summary().csCues, 95);
  CHECK_EQ_INT(manifest.summary().mappedAssets, 790);
  CHECK_EQ_INT(manifest.summary().unmappedWaves, 100);
  CHECK_EQ_INT(manifest.summary().unreferencedAssets, 14);
  CHECK_EQ_INT(manifest.summary().unresolvedSoundClass, 4);
  CHECK(manifest.summary().sourceShaMatch);

  AudioCatalog catalog;
  CHECK(catalog.loadFromFile(kRealCatalogPath, &err));
  CHECK(err.empty());
  CHECK(catalog.loaded());
  CHECK_EQ_INT(catalog.size(), 890);
  CHECK(catalog.fragmentSha256() ==
        "aa328659d8e1ac15a6a9f4680ef2da583080b86c3c8ad52bcb6b4e8c870b9c85");
  CHECK(catalog.manifestSha256() ==
        "2d0a4858e23551807c5533aa64a36a3396aaf4e8909f71bda5042e98bafc4fa3");
  const AudioCatalogSummary& sum = catalog.summary();
  CHECK_EQ_INT(sum.entries, 890);
  CHECK_EQ_INT(sum.ondemand, 817);
  CHECK_EQ_INT(sum.stream, 73);
  CHECK_EQ_INT(sum.loopAssets, 33);
  CHECK_EQ_INT(sum.rawBytesTotal, 988820236);
  CHECK_EQ_INT(sum.rawBytesOnDemand, 369301386);
  CHECK_EQ_INT(sum.rawBytesStream, 619518850);
  CHECK_EQ_INT(sum.byCategory.size(), 4);
  CHECK_EQ_INT(sum.byCategory.at("bgm"), 31);
  CHECK_EQ_INT(sum.byCategory.at("me"), 6);
  CHECK_EQ_INT(sum.byCategory.at("se"), 144);
  CHECK_EQ_INT(sum.byCategory.at("voice"), 709);
  CHECK_EQ_INT(sum.byPriorityLabel.size(), 4);
  CHECK_EQ_INT(sum.byPriorityLabel.at("P0"), 108);
  CHECK_EQ_INT(sum.byPriorityLabel.at("P1"), 73);
  CHECK_EQ_INT(sum.byPriorityLabel.at("P2"), 698);
  CHECK_EQ_INT(sum.byPriorityLabel.at("P3"), 11);
  CHECK_EQ_INT(sum.byChannels.size(), 2);
  CHECK_EQ_INT(sum.byChannels.at("1"), 699);
  CHECK_EQ_INT(sum.byChannels.at("2"), 191);
  CHECK_EQ_INT(sum.bySampleRate.size(), 2);
  CHECK_EQ_INT(sum.bySampleRate.at("44100"), 1);
  CHECK_EQ_INT(sum.bySampleRate.at("48000"), 889);

  const AudioCatalogEntry* bgm010 = catalog.find("bgm/bgm010");
  CHECK(bgm010 != nullptr);
  if (bgm010 != nullptr) {
    CHECK(bgm010->assetId == "bgm/bgm010");
    CHECK(bgm010->registryPath == "audio/bgm/bgm010");
    CHECK(bgm010->category == "bgm");
    CHECK(bgm010->bus == "BGM");
    CHECK(bgm010->residency == "stream");
    CHECK(bgm010->isStream());
    CHECK(!bgm010->isOnDemand());
    CHECK(bgm010->format == "pcm_s16le");
    CHECK(bgm010->codec == "none");
    CHECK_EQ_INT(bgm010->rawSize, 23040000);
    CHECK_EQ_INT(bgm010->priority, 16);
    CHECK(bgm010->priorityLabel == "P0");
    CHECK(bgm010->loop);
    CHECK_EQ_INT(bgm010->meta.sampleRate, 48000);
    CHECK_EQ_INT(bgm010->meta.channels, 2);
    CHECK(bgm010->meta.sampleFormat == "s16le");
    CHECK_EQ_INT(bgm010->meta.durationMs, 120000);
    CHECK(bgm010->meta.loop);
    CHECK(bgm010->hasChunkSize);
    CHECK_EQ_INT(bgm010->chunkSize, 65536);
    CHECK_EQ_INT(bgm010->frameCount(), 5760000);
    CHECK(catalog.findByRegistryPath("audio/bgm/bgm010") == bgm010);
  }
  const AudioCatalogEntry* memo = catalog.find("se/YourMemoOpen");
  CHECK(memo != nullptr);
  if (memo != nullptr) {
    CHECK(memo->registryPath == "audio/se/yourmemoopen");
    CHECK(memo->category == "se");
    CHECK(memo->bus == "SFX");
    CHECK(memo->residency == "ondemand");
    CHECK(memo->isOnDemand());
    CHECK_EQ_INT(memo->rawSize, 95200);
    CHECK_EQ_INT(memo->priority, 64);
    CHECK(memo->priorityLabel == "P1");
    CHECK(!memo->loop);
    CHECK_EQ_INT(memo->meta.sampleRate, 44100);
    CHECK_EQ_INT(memo->meta.channels, 2);
    CHECK_EQ_INT(memo->meta.durationMs, 540);
    CHECK(!memo->hasChunkSize);
    CHECK_EQ_INT(memo->chunkSize, 0);
    CHECK_EQ_INT(memo->frameCount(), 23800);
  }
  CHECK(catalog.find("nope/missing") == nullptr);
  CHECK(catalog.findByRegistryPath("audio/nope/missing") == nullptr);

  const AudioCatalogEntry* inconsistent = catalog.find("se/ExpGauge_Loop");
  CHECK(inconsistent != nullptr);
  if (inconsistent != nullptr) {
    CHECK_EQ_INT(inconsistent->meta.sampleRate, 48000);
  }

  err = "stale";
  CHECK(catalog.validateAgainstManifest(manifest, &err));
  CHECK(err.empty());

  size_t mismatches = 0;
  size_t matched = 0;
  for (const auto& kv : manifest.assets()) {
    const AudioCatalogEntry* e = catalog.find(kv.first);
    if (e == nullptr) {
      continue;
    }
    ++matched;
    if (e->category != kv.second.category || e->bus != kv.second.bus ||
        e->loop != kv.second.defaultLoop ||
        e->registryPath != audioRegistryPathForAssetId(kv.first)) {
      ++mismatches;
    }
  }
  CHECK_EQ_INT(matched, 890);
  CHECK_EQ_INT(mismatches, 0);
  CHECK(audioRegistryPathForAssetId("SE/ClickButton") == "audio/se/clickbutton");
  CHECK(audioRegistryPathForAssetId("me/Me001") == "audio/me/me001");

  // Real committed metadata initializes the service end to end (registry is the
  // synthetic fixture because the real 989 MB audio packs are not present on
  // this host; init only validates catalog/manifest coverage).
  {
    AudioService svc;
    AudioServiceConfig cfg;
    cfg.manifestPath = kRealManifestPath;
    cfg.catalogPath = kRealCatalogPath;
    cfg.registry = gRegistry.get();
    err = "stale";
    CHECK(svc.init(cfg, &err));
    CHECK(err.empty());
    CHECK(svc.isInitialized());
    CHECK_EQ_INT(svc.catalog().size(), 890);
    CHECK_EQ_INT(svc.manifest().assets().size(), 890);
    CHECK(svc.provider() != nullptr);
    CHECK(svc.controller() != nullptr);
    CHECK_EQ_INT(svc.controller()->sePoolCapacity(), 16);
    CHECK_EQ_INT(svc.controller()->sePoolMaxPerCue(), 4);
    CHECK(svc.controller()->hasDuckTrigger("voice_active"));
    CHECK_EQ_INT(svc.manifest().soundClassBuses().count("SC_UI"), 0);
    // Real manifest has no SC_UI entry.
    CHECK(svc.setSoundClassGain("SC_UI", 0.5f) == 0);
    CHECK_EQ_INT(svc.stats().commandsRejected, 1);
    const AudioRequestId id = svc.setSoundClassGain("SC_SE", 0.5f);
    CHECK(id != 0);
    svc.render(nullptr, 0);
    CHECK_NEAR(svc.stats().sfxGain, 0.5f, 1e-6);
    AudioCommandResult r;
    CHECK(svc.pollResult(r));
    CHECK_EQ_INT(r.requestId, id);
    CHECK(r.ok);
    CHECK(r.kind == AudioCommandKind::SetSoundClassGain);
    CHECK_EQ_INT(svc.stats().commandsApplied, 1);
    svc.shutdown();
    CHECK(!svc.isInitialized());
  }
}

// ---------------------------------------------------------------------------
// Suite 2: catalog loader / validator error handling
// ---------------------------------------------------------------------------

void suiteCatalogValidation() {
  std::string catalogText;
  CHECK(readFileText(fixturePath("audio_catalog.json"), catalogText));
  if (catalogText.empty()) return;

  std::string err;
  {
    AudioCatalog bad;
    CHECK(!bad.loadFromJson("{", &err));
    CHECK(!err.empty());
    CHECK(!bad.loaded());
    CHECK(bad.empty());
  }
  {
    AudioCatalog bad;
    std::string schemaText = catalogText;
    CHECK(replaceOnce(schemaText, "\"schema\": \"dgps4.audio_catalog/v1\"",
                      "\"schema\": \"dgps4.audio_catalog/v2\""));
    CHECK(!bad.loadFromJson(schemaText, &err));
    CHECK(err.find("schema") != std::string::npos);
    CHECK(!bad.loaded());
    CHECK(bad.empty());
  }
  {
    AudioCatalog bad;
    std::string summaryText = catalogText;
    CHECK(replaceOnce(summaryText, "\"raw_bytes_total\": 52884",
                      "\"raw_bytes_total\": 52885"));
    CHECK(!bad.loadFromJson(summaryText, &err));
    CHECK(err.find("summary") != std::string::npos);
    CHECK(!bad.loaded());
  }
  {
    AudioCatalog bad;
    std::string pathText = catalogText;
    CHECK(replaceOnce(pathText, "\"registry_path\": \"audio/se/clickbutton\"",
                      "\"registry_path\": \"audio/se/ClickButton\""));
    CHECK(!bad.loadFromJson(pathText, &err));
    CHECK(err.find("canonical") != std::string::npos || err.find("registry_path") != std::string::npos);
    CHECK(!bad.loaded());
  }
  {
    AudioCatalog bad;
    std::string chunkText = catalogText;
    CHECK(replaceOnce(chunkText, "\"raw_size\": 1920,", "\"raw_size\": 1921,"));
    CHECK(!bad.loadFromJson(chunkText, &err));
    CHECK(!err.empty());
    CHECK(!bad.loaded());
  }

  AudioCatalog cat;
  CHECK(cat.loadFromFile(fixturePath("audio_catalog.json"), &err));
  CHECK(err.empty());
  CHECK_EQ_INT(cat.size(), 11);
  // Failed reload leaves the previously loaded catalog intact.
  CHECK(!cat.loadFromJson("{", &err));
  CHECK(cat.loaded());
  CHECK_EQ_INT(cat.size(), 11);
  CHECK(cat.find("se/ClickButton") != nullptr);
  CHECK_EQ_INT(cat.summary().entries, 11);
  CHECK_EQ_INT(cat.summary().ondemand, 8);
  CHECK_EQ_INT(cat.summary().stream, 3);
  CHECK_EQ_INT(cat.summary().loopAssets, 2);
  CHECK_EQ_INT(cat.summary().rawBytesTotal, 52884);
  CHECK_EQ_INT(cat.summary().rawBytesOnDemand, 30084);
  CHECK_EQ_INT(cat.summary().rawBytesStream, 22800);
  CHECK_EQ_INT(cat.summary().byCategory.at("bgm"), 2);
  CHECK_EQ_INT(cat.summary().byCategory.at("me"), 1);
  CHECK_EQ_INT(cat.summary().byCategory.at("se"), 6);
  CHECK_EQ_INT(cat.summary().byCategory.at("voice"), 2);
  CHECK_EQ_INT(cat.summary().byPriorityLabel.at("P0"), 3);
  CHECK_EQ_INT(cat.summary().byPriorityLabel.at("P1"), 4);
  CHECK_EQ_INT(cat.summary().byPriorityLabel.at("P2"), 4);
  CHECK_EQ_INT(cat.summary().byChannels.at("1"), 6);
  CHECK_EQ_INT(cat.summary().byChannels.at("2"), 5);
  CHECK_EQ_INT(cat.summary().bySampleRate.at("44100"), 1);
  CHECK_EQ_INT(cat.summary().bySampleRate.at("48000"), 10);

  // Coverage mismatches in both directions.
  CueManifest fixtureManifest;
  err.clear();
  CHECK(fixtureManifest.loadFromFile(fixturePath("audio_cue_manifest.json"), &err));
  CHECK(err.empty());
  CHECK_EQ_INT(fixtureManifest.assets().size(), 11);
  CHECK_EQ_INT(fixtureManifest.cues().size(), 7);
  err = "stale";
  CHECK(cat.validateAgainstManifest(fixtureManifest, &err));
  CHECK(err.empty());

  CueManifest realManifest;
  CHECK(realManifest.loadFromFile(kRealManifestPath, &err));
  CHECK(!cat.validateAgainstManifest(realManifest, &err));
  CHECK(err.find("coverage") == std::string::npos); // direct validator message
  CHECK(!err.empty());

  AudioCatalog realCatalog;
  CHECK(realCatalog.loadFromFile(kRealCatalogPath, &err));
  CHECK(!realCatalog.validateAgainstManifest(fixtureManifest, &err));
  CHECK(!err.empty());

  AudioCatalog empty;
  CHECK(!empty.validateAgainstManifest(fixtureManifest, &err));
  CHECK(err.find("not loaded") != std::string::npos);
}

// ---------------------------------------------------------------------------
// Suite 3: AssetRegistryCueAssetProvider
// ---------------------------------------------------------------------------

void suiteProvider() {
  AudioCatalog catalog;
  std::string err;
  CHECK(catalog.loadFromFile(fixturePath("audio_catalog.json"), &err));
  CHECK_EQ_INT(catalog.size(), 11);

  {
    AssetRegistryCueAssetProvider provider(*gRegistry, catalog);
    AssetRegistryAudioProviderStats s = provider.stats();
    CHECK_EQ_INT(s.clipRequests, 0);
    CHECK_EQ_INT(s.streamRequests, 0);
    CHECK_EQ_INT(s.cacheEntries, 0);
    CHECK_EQ_INT(s.cacheBytes, 0);
    CHECK_EQ_INT(s.unexplainedMissing, 0);
    CHECK_EQ_INT(provider.options().maxCachedClips, 128);

    // ---- ondemand loadClip decode
    auto click = provider.loadClip("se/ClickButton");
    CHECK(click != nullptr);
    if (click) {
      CHECK_EQ_INT(click->sampleRate(), 48000);
      CHECK_EQ_INT(click->channels(), 2);
      CHECK_EQ_INT(click->frameCount(), 480);
      CHECK_EQ_INT(click->sampleCount(), 960);
      CHECK_NEAR(click->data()[0], pcm16ToFloat(16384), 1e-9);
      CHECK_NEAR(click->data()[1], pcm16ToFloat(8192), 1e-9);
      CHECK_NEAR(click->data()[479 * 2], pcm16ToFloat(16384), 1e-9);
      CHECK_NEAR(click->data()[479 * 2 + 1], pcm16ToFloat(8192), 1e-9);
    }
    s = provider.stats();
    CHECK_EQ_INT(s.clipRequests, 1);
    CHECK_EQ_INT(s.cacheMisses, 1);
    CHECK_EQ_INT(s.cacheHits, 0);
    CHECK_EQ_INT(s.clipsLoaded, 1);
    CHECK_EQ_INT(s.cacheEntries, 1);
    CHECK_EQ_INT(s.cacheBytes, 480 * 2 * static_cast<int>(sizeof(float)));

    // ---- cache hit returns the same clip
    auto click2 = provider.loadClip("se/ClickButton");
    CHECK(click2 == click);
    s = provider.stats();
    CHECK_EQ_INT(s.clipRequests, 2);
    CHECK_EQ_INT(s.cacheHits, 1);
    CHECK_EQ_INT(s.cacheMisses, 1);
    CHECK_EQ_INT(s.clipsLoaded, 1);

    // ---- 44.1 kHz stereo clip keeps its native sample rate
    auto memo = provider.loadClip("se/YourMemoOpen");
    CHECK(memo != nullptr);
    if (memo) {
      CHECK_EQ_INT(memo->sampleRate(), 44100);
      CHECK_EQ_INT(memo->channels(), 2);
      CHECK_EQ_INT(memo->frameCount(), 441);
      CHECK_NEAR(memo->data()[0], pcm16ToFloat(16384), 1e-9);
      CHECK_NEAR(memo->data()[440 * 2 + 1], pcm16ToFloat(16384), 1e-9);
    }
    s = provider.stats();
    CHECK_EQ_INT(s.clipsLoaded, 2);
    CHECK_EQ_INT(s.cacheMisses, 2);
    CHECK_EQ_INT(s.cacheEntries, 2);

    // ---- stream entry assembled into a clip through stream chunks
    auto loopBgm = provider.loadClip("bgm/LoopBgm");
    CHECK(loopBgm != nullptr);
    if (loopBgm) {
      CHECK_EQ_INT(loopBgm->sampleRate(), 48000);
      CHECK_EQ_INT(loopBgm->channels(), 2);
      CHECK_EQ_INT(loopBgm->frameCount(), 3000);
      CHECK_NEAR(loopBgm->data()[0], pcm16ToFloat(16384), 1e-9);
      CHECK_NEAR(loopBgm->data()[1], pcm16ToFloat(16384), 1e-9);
      CHECK_NEAR(loopBgm->data()[2999 * 2], pcm16ToFloat(16384), 1e-9);
      CHECK_NEAR(loopBgm->data()[2999 * 2 + 1], pcm16ToFloat(16384), 1e-9);
    }
    s = provider.stats();
    CHECK_EQ_INT(s.clipsLoaded, 3);
    CHECK_EQ_INT(s.cacheMisses, 3);
    CHECK_EQ_INT(s.cacheEntries, 3);
    CHECK_EQ_INT(s.streamChunksLoaded, 3);
    CHECK_EQ_INT(s.streamFramesRead, 3000);
    CHECK_EQ_INT(s.streamRewinds, 0);
    CHECK_EQ_INT(s.streamChunkErrors, 0);
    CHECK_EQ_INT(s.cacheBytes,
                 480 * 2 * 4 + 441 * 2 * 4 + 3000 * 2 * 4);

    // ---- stream voice entry (CueController voices use loadClip)
    auto line = provider.loadClip("voice/Line");
    CHECK(line != nullptr);
    if (line) {
      CHECK_EQ_INT(line->sampleRate(), 48000);
      CHECK_EQ_INT(line->channels(), 1);
      CHECK_EQ_INT(line->frameCount(), 2400);
      CHECK_NEAR(line->data()[0], pcm16ToFloat(16384), 1e-9);
      CHECK_NEAR(line->data()[2399], pcm16ToFloat(16384), 1e-9);
    }
    s = provider.stats();
    CHECK_EQ_INT(s.clipsLoaded, 4);
    CHECK_EQ_INT(s.streamChunksLoaded, 5);
    CHECK_EQ_INT(s.streamFramesRead, 5400);

    // ---- failure classification buckets
    CHECK(provider.loadClip("nope/Missing") == nullptr);
    s = provider.stats();
    CHECK_EQ_INT(s.catalogMisses, 1);
    CHECK_EQ_INT(s.unexplainedMissing, 0);

    CHECK(provider.loadClip("se/GhostAsset") == nullptr);
    s = provider.stats();
    CHECK_EQ_INT(s.registryMisses, 1);

    CHECK(provider.loadClip("se/MismatchMeta") == nullptr);
    s = provider.stats();
    CHECK_EQ_INT(s.metadataMismatches, 1);

    CHECK(provider.loadClip("se/UnsupportedFormat") == nullptr);
    s = provider.stats();
    CHECK_EQ_INT(s.unsupportedFormats, 1);
    CHECK_EQ_INT(s.decodeErrors, 0);
    CHECK_EQ_INT(s.unexplainedMissing, 0);
    CHECK_EQ_INT(s.clipRequests, 9);

    // ---- openStream on a stream entry: chunked reads, EOF, rewind
    auto stream = provider.openStream("bgm/BgmOnce");
    CHECK(stream != nullptr);
    if (stream) {
      CHECK_EQ_INT(stream->sampleRate(), 48000);
      CHECK_EQ_INT(stream->channels(), 2);
      std::vector<float> buf(1000 * 2, -1.0f);
      CHECK_EQ_INT(stream->readFrames(buf.data(), 1000), 1000);
      CHECK_NEAR(buf[0], pcm16ToFloat(8192), 1e-9);
      CHECK_NEAR(buf[1], pcm16ToFloat(8192), 1e-9);
      CHECK_NEAR(buf[1000 * 2 - 1], pcm16ToFloat(8192), 1e-9);
      s = provider.stats();
      CHECK_EQ_INT(s.streamChunksLoaded, 6);
      CHECK_EQ_INT(s.streamFramesRead, 6400);
      CHECK_EQ_INT(s.streamRewinds, 0);

      buf.assign(400 * 2, -1.0f);
      CHECK_EQ_INT(stream->readFrames(buf.data(), 400), 400);
      s = provider.stats();
      CHECK_EQ_INT(s.streamChunksLoaded, 7);
      CHECK_EQ_INT(s.streamFramesRead, 6800);
      CHECK_NEAR(buf[0], pcm16ToFloat(8192), 1e-9);
      CHECK_NEAR(buf[400 * 2 - 1], pcm16ToFloat(8192), 1e-9);

      buf.assign(100 * 2, -1.0f);
      CHECK_EQ_INT(stream->readFrames(buf.data(), 100), 100);
      CHECK_EQ_INT(stream->readFrames(buf.data(), 10), 0);
      s = provider.stats();
      CHECK_EQ_INT(s.streamFramesRead, 6900);
      CHECK_EQ_INT(s.streamRewinds, 0);

      CHECK(stream->rewind());
      s = provider.stats();
      CHECK_EQ_INT(s.streamRewinds, 1);
      buf.assign(10 * 2, -1.0f);
      CHECK_EQ_INT(stream->readFrames(buf.data(), 10), 10);
      CHECK_NEAR(buf[0], pcm16ToFloat(8192), 1e-9);
      s = provider.stats();
      CHECK_EQ_INT(s.streamChunksLoaded, 8);
      CHECK_EQ_INT(s.streamFramesRead, 6910);
      CHECK_EQ_INT(s.streamRequests, 1);
      CHECK_EQ_INT(s.streamsOpened, 1);

      const dg::assets::CacheStats regStats = gRegistry->stats();
      CHECK(regStats.stream_reads >= 8);
      CHECK(regStats.stream_bytes >= 22800);
    }

    // ---- openStream on an ondemand entry: MemoryAudioStream over cached clip
    auto memStream = provider.openStream("se/ClickButton");
    CHECK(memStream != nullptr);
    if (memStream) {
      CHECK_EQ_INT(memStream->sampleRate(), 48000);
      CHECK_EQ_INT(memStream->channels(), 2);
      std::vector<float> buf(480 * 2, -1.0f);
      CHECK_EQ_INT(memStream->readFrames(buf.data(), 480), 480);
      CHECK_NEAR(buf[0], pcm16ToFloat(16384), 1e-9);
      CHECK_NEAR(buf[1], pcm16ToFloat(8192), 1e-9);
      CHECK_NEAR(buf[480 * 2 - 1], pcm16ToFloat(8192), 1e-9);
      CHECK_EQ_INT(memStream->readFrames(buf.data(), 1), 0);
      CHECK(memStream->rewind());
      CHECK_EQ_INT(memStream->readFrames(buf.data(), 1), 1);
    }
    s = provider.stats();
    CHECK_EQ_INT(s.streamRequests, 2);
    CHECK_EQ_INT(s.streamsOpened, 2);
    CHECK_EQ_INT(s.cacheHits, 2); // ondemand openStream used the cached clip
    CHECK_EQ_INT(s.streamRewinds, 1);
    CHECK_EQ_INT(s.unexplainedMissing, 0);

    // ---- preload + clearCache
    CHECK(provider.preloadClip("se/YourMemoOpen")); // cached now
    CHECK(!provider.preloadClip("se/GhostAsset"));
    s = provider.stats();
    CHECK_EQ_INT(s.preloadRequests, 2);
    CHECK_EQ_INT(s.preloadFailures, 1);
    CHECK_EQ_INT(s.clipsLoaded, 4);
    CHECK_EQ_INT(s.cacheEntries, 4);
    CHECK_EQ_INT(s.cacheBytes,
                 480 * 2 * 4 + 441 * 2 * 4 + 3000 * 2 * 4 + 2400 * 4);
    CHECK_EQ_INT(s.registryMisses, 2);

    provider.clearCache();
    s = provider.stats();
    CHECK_EQ_INT(s.cacheEntries, 0);
    CHECK_EQ_INT(s.cacheBytes, 0);
    auto click3 = provider.loadClip("se/ClickButton");
    CHECK(click3 != nullptr);
    s = provider.stats();
    CHECK_EQ_INT(s.cacheMisses, 5);
    CHECK_EQ_INT(s.cacheHits, 3);
    CHECK_EQ_INT(s.clipsLoaded, 5);
    CHECK_EQ_INT(s.cacheEntries, 1);
    CHECK_EQ_INT(s.cacheBytes, 480 * 2 * 4);
    CHECK_EQ_INT(s.unexplainedMissing, 0);
    CHECK_EQ_INT(s.streamChunkErrors, 0);
  }

  // ---- LRU eviction by cached clip count
  {
    AssetRegistryAudioProviderOptions opts;
    opts.maxCachedClips = 2;
    opts.maxCachedClipBytes = 64ull * 1024ull * 1024ull;
    AssetRegistryCueAssetProvider p(*gRegistry, catalog, opts);
    auto c1 = p.loadClip("se/ClickButton");
    auto c2 = p.loadClip("se/YourMemoOpen");
    CHECK(c1 != nullptr);
    CHECK(c2 != nullptr);
    auto c1Again = p.loadClip("se/ClickButton"); // hit -> most recently used
    CHECK(c1Again == c1);
    auto c3 = p.loadClip("me/Me001"); // evicts YourMemoOpen
    CHECK(c3 != nullptr);
    AssetRegistryAudioProviderStats st = p.stats();
    CHECK_EQ_INT(st.cacheEntries, 2);
    CHECK_EQ_INT(st.cacheEvictions, 1);
    CHECK_EQ_INT(st.cacheHits, 1);
    CHECK_EQ_INT(st.cacheMisses, 3);
    CHECK_EQ_INT(st.clipsLoaded, 3);
    CHECK_EQ_INT(st.cacheBytes, 480 * 2 * 4 + 480 * 4);
    auto c2Again = p.loadClip("se/YourMemoOpen"); // miss, evicts ClickButton
    CHECK(c2Again != nullptr);
    st = p.stats();
    CHECK_EQ_INT(st.cacheEntries, 2);
    CHECK_EQ_INT(st.cacheEvictions, 2);
    CHECK_EQ_INT(st.cacheMisses, 4);
    CHECK_EQ_INT(st.clipsLoaded, 4);
    CHECK_EQ_INT(st.cacheBytes, 480 * 4 + 441 * 2 * 4);
    CHECK_EQ_INT(st.unexplainedMissing, 0);
  }

  // ---- eviction by cached byte budget
  {
    AssetRegistryAudioProviderOptions opts;
    opts.maxCachedClips = 10;
    opts.maxCachedClipBytes = 4000;
    AssetRegistryCueAssetProvider p(*gRegistry, catalog, opts);
    CHECK(p.loadClip("se/ClickButton") != nullptr); // 3840 bytes fits
    AssetRegistryAudioProviderStats st = p.stats();
    CHECK_EQ_INT(st.cacheEntries, 1);
    CHECK_EQ_INT(st.cacheBytes, 3840);
    CHECK(p.loadClip("se/YourMemoOpen") != nullptr); // 3528 -> evicts ClickButton
    st = p.stats();
    CHECK_EQ_INT(st.cacheEntries, 1);
    CHECK_EQ_INT(st.cacheBytes, 3528);
    CHECK_EQ_INT(st.cacheEvictions, 1);
    CHECK(p.loadClip("me/Me001") != nullptr); // 1920 -> evicts YourMemoOpen
    st = p.stats();
    CHECK_EQ_INT(st.cacheEntries, 1);
    CHECK_EQ_INT(st.cacheBytes, 1920);
    CHECK_EQ_INT(st.cacheEvictions, 2);
  }

  // ---- a clip larger than the byte budget is decoded but never cached
  {
    AssetRegistryAudioProviderOptions opts;
    opts.maxCachedClips = 10;
    opts.maxCachedClipBytes = 1000;
    AssetRegistryCueAssetProvider p(*gRegistry, catalog, opts);
    CHECK(p.loadClip("se/ClickButton") != nullptr);
    AssetRegistryAudioProviderStats st = p.stats();
    CHECK_EQ_INT(st.cacheEntries, 0);
    CHECK_EQ_INT(st.cacheBytes, 0);
    CHECK_EQ_INT(st.clipsLoaded, 1);
    CHECK_EQ_INT(st.cacheMisses, 1);
    CHECK(p.loadClip("se/ClickButton") != nullptr);
    st = p.stats();
    CHECK_EQ_INT(st.cacheEntries, 0);
    CHECK_EQ_INT(st.cacheBytes, 0);
    CHECK_EQ_INT(st.clipsLoaded, 2);
    CHECK_EQ_INT(st.cacheMisses, 2);
    CHECK_EQ_INT(st.cacheHits, 0);
  }

  // ---- caching disabled via either zero limit
  for (int mode = 0; mode < 2; ++mode) {
    AssetRegistryAudioProviderOptions opts;
    opts.maxCachedClips = mode == 0 ? 0 : 10;
    opts.maxCachedClipBytes = mode == 0 ? 64ull * 1024ull * 1024ull : 0;
    AssetRegistryCueAssetProvider p(*gRegistry, catalog, opts);
    CHECK(p.loadClip("se/ClickButton") != nullptr);
    CHECK(p.loadClip("se/ClickButton") != nullptr);
    AssetRegistryAudioProviderStats st = p.stats();
    CHECK_EQ_INT(st.cacheEntries, 0);
    CHECK_EQ_INT(st.cacheBytes, 0);
    CHECK_EQ_INT(st.cacheHits, 0);
    CHECK_EQ_INT(st.cacheMisses, 2);
    CHECK_EQ_INT(st.clipsLoaded, 2);
    CHECK_EQ_INT(st.unexplainedMissing, 0);
  }
}

// ---------------------------------------------------------------------------
// Suite 4: AudioService init/config/shutdown validation and uninitialized API
// ---------------------------------------------------------------------------

void suiteInitUninitialized() {
  // ---- uninitialized service contract
  {
    AudioService svc;
    CHECK(!svc.isInitialized());
    const AudioServiceStats st = svc.stats();
    CHECK(!st.initialized);
    CHECK_EQ_INT(st.framesRendered, 0);
    CHECK_EQ_INT(st.renderCalls, 0);
    CHECK_EQ_INT(st.commandsEnqueued, 0);
    CHECK_EQ_INT(st.commandsApplied, 0);
    CHECK_EQ_INT(st.commandsDropped, 0);
    CHECK_EQ_INT(st.commandsRejected, 0);
    CHECK_EQ_INT(st.resultsPending, 0);
    CHECK_EQ_INT(st.eventsPending, 0);
    CHECK_NEAR(st.masterVolume, 1.0f, 0.0);
    CHECK_NEAR(st.bgmDuckFactor, 1.0f, 0.0);
    CHECK_NEAR(st.bgmGain, 1.0f, 0.0);
    CHECK_NEAR(st.sfxGain, 1.0f, 0.0);
    CHECK_NEAR(st.voiceGain, 1.0f, 0.0);
    CHECK_NEAR(st.uiGain, 1.0f, 0.0);
    CHECK_NEAR(st.masterBusGain, 1.0f, 0.0);
    CHECK_EQ_INT(st.activeBgm, 0);
    CHECK_EQ_INT(st.activeSe, 0);
    CHECK_EQ_INT(st.activeVoice, 0);

    CHECK_EQ_INT(svc.playAsset("se/ClickButton"), 0);
    CHECK_EQ_INT(svc.playBgm("SC_LoopBgm"), 0);
    CHECK_EQ_INT(svc.playSe("SC_ClickButton"), 0);
    CHECK_EQ_INT(svc.playVoice("voice/Line"), 0);
    CHECK_EQ_INT(svc.stopBgm(), 0);
    CHECK_EQ_INT(svc.stopAllBgm(), 0);
    CHECK_EQ_INT(svc.setBgmPaused(BgmSlot::A, true), 0);
    CHECK_EQ_INT(svc.stopSe(1), 0);
    CHECK_EQ_INT(svc.stopAllSe(), 0);
    CHECK_EQ_INT(svc.stopVoice(1), 0);
    CHECK_EQ_INT(svc.stopAllVoices(), 0);
    CHECK_EQ_INT(svc.setMasterVolume(0.5f), 0);
    CHECK_NEAR(svc.masterVolume(), 1.0f, 0.0);
    CHECK_EQ_INT(svc.setBusGain(BusId::BGM, 0.5f), 0);
    CHECK_EQ_INT(svc.setBusMuted(BusId::BGM, true), 0);
    CHECK_EQ_INT(svc.setSoundClassGain("SC_BGM", 0.5f), 0);
    CHECK_EQ_INT(svc.setSoundClassMuted("SC_BGM", true), 0);
    CHECK_EQ_INT(svc.setDuckTrigger("manual", BusId::BGM, 0.5f, 1, 10.0f, 10.0f), 0);
    CHECK_EQ_INT(svc.setDuckTriggerActive("manual", true), 0);
    CHECK_EQ_INT(svc.clearDuckTrigger("manual"), 0);
    CHECK_EQ_INT(svc.clearAllDuckTriggers(), 0);
    CHECK_EQ_INT(svc.stats().commandsRejected, 0);
    CHECK_EQ_INT(svc.stats().commandsEnqueued, 0);

    AudioCommandResult r;
    AudioServiceEvent ev;
    CHECK(!svc.pollResult(r));
    CHECK(!svc.pollEvent(ev));
    CHECK(!svc.preloadAsset("se/ClickButton"));
    CHECK_EQ_INT(svc.preloadCue("SC_ClickButton"), 0);
    CHECK(svc.provider() == nullptr);
    CHECK(svc.controller() == nullptr);
    CHECK(svc.controller() == nullptr);
    CHECK(!svc.catalog().loaded());
    CHECK(svc.manifest().assets().empty());

    std::vector<float> buf(32 * 2, 7.0f);
    svc.render(buf.data(), 32);
    for (float v : buf) CHECK(v == 0.0f);
    svc.render(nullptr, 0);
    svc.render(nullptr, 32);
    std::vector<int16_t> pcm(32 * 2, 1234);
    svc.renderInt16(pcm.data(), 32);
    for (int16_t v : pcm) CHECK_EQ_INT(v, 0);
    svc.renderInt16(nullptr, 32);
    buf.assign(32 * 2, 7.0f);
    svc.renderCallback(nullptr, buf.data(), 32);
    for (float v : buf) CHECK(v == 0.0f);
    buf.assign(32 * 2, 7.0f);
    svc.renderCallback(&svc, buf.data(), 32);
    for (float v : buf) CHECK(v == 0.0f);
    svc.shutdown();
    CHECK(!svc.isInitialized());
  }

  auto expectInitFail = [](const AudioServiceConfig& cfg, const std::string& needle) {
    AudioService bad;
    std::string err = "stale";
    const bool ok = bad.init(cfg, &err);
    CHECK(!ok);
    if (ok) return;
    CHECK(!bad.isInitialized());
    if (err.find(needle) == std::string::npos) {
      std::cout << "      init error was: " << err << " (expected '" << needle << "')\n";
    }
    CHECK(err.find(needle) != std::string::npos);
    CHECK(bad.provider() == nullptr);
    CHECK(bad.controller() == nullptr);
    CHECK_EQ_INT(bad.playSe("SC_ClickButton"), 0);
  };

  std::string manifestText;
  std::string catalogText;
  CHECK(readFileText(fixturePath("audio_cue_manifest.json"), manifestText));
  CHECK(readFileText(fixturePath("audio_catalog.json"), catalogText));
  CHECK(!manifestText.empty());
  CHECK(!catalogText.empty());

  {
    AudioServiceConfig cfg; // no registry, no paths
    expectInitFail(cfg, "registry");

    cfg = fixtureConfig();
    cfg.registry = nullptr;
    expectInitFail(cfg, "registry");

    AssetRegistry unmounted;
    CHECK(!unmounted.mounted());
    cfg = fixtureConfig();
    cfg.registry = &unmounted;
    expectInitFail(cfg, "not mounted");

    cfg = fixtureConfig();
    cfg.manifestPath.clear();
    cfg.catalogPath.clear();
    expectInitFail(cfg, "manifestPath");

    cfg = fixtureConfig();
    cfg.catalogPath.clear();
    expectInitFail(cfg, "catalogPath");

    cfg = fixtureConfig();
    cfg.manifestPath = fixturePath("missing_manifest.json");
    expectInitFail(cfg, "manifest");

    cfg = fixtureConfig();
    cfg.catalogPath = fixturePath("missing_catalog.json");
    expectInitFail(cfg, "catalog");

    cfg = fixtureConfig();
    cfg.manifestPath.clear();
    cfg.manifestJson = "{";
    cfg.catalogJson = catalogText;
    expectInitFail(cfg, "manifest");

    cfg = fixtureConfig();
    cfg.manifestJson = manifestText;
    cfg.catalogJson = "{";
    expectInitFail(cfg, "catalog");

    // Coverage validation in both directions.
    cfg = fixtureConfig();
    cfg.manifestPath = kRealManifestPath;
    cfg.catalogPath = fixturePath("audio_catalog.json");
    expectInitFail(cfg, "coverage");

    cfg = fixtureConfig();
    cfg.manifestPath = fixturePath("audio_cue_manifest.json");
    cfg.catalogPath = kRealCatalogPath;
    expectInitFail(cfg, "coverage");

    const float nan = std::numeric_limits<float>::quiet_NaN();
    const float inf = std::numeric_limits<float>::infinity();
    cfg = fixtureConfig();
    cfg.masterVolume = nan;
    expectInitFail(cfg, "masterVolume");

    cfg = fixtureConfig();
    cfg.masterVolume = inf;
    expectInitFail(cfg, "masterVolume");

    cfg = fixtureConfig();
    cfg.overrideSePool = true;
    cfg.sePoolCapacity = 0;
    cfg.sePoolMaxPerCue = 2;
    expectInitFail(cfg, "SE pool");

    cfg = fixtureConfig();
    cfg.overrideSePool = true;
    cfg.sePoolCapacity = 3;
    cfg.sePoolMaxPerCue = 0;
    expectInitFail(cfg, "SE pool");

    cfg = fixtureConfig();
    cfg.overrideSePool = true;
    cfg.sePoolCapacity = 100000;
    cfg.sePoolMaxPerCue = 1;
    expectInitFail(cfg, "SE pool");
  }

  // ---- inline JSON precedence, master volume clamp, double init, shutdown
  {
    AudioService svc;
    AudioServiceConfig cfg = fixtureConfig();
    cfg.manifestPath = fixturePath("missing_manifest.json");
    cfg.catalogPath = fixturePath("missing_catalog.json");
    cfg.manifestJson = manifestText;
    cfg.catalogJson = catalogText;
    cfg.masterVolume = 10.0f;
    std::string err = "stale";
    CHECK(svc.init(cfg, &err));
    CHECK(err.empty());
    CHECK(svc.isInitialized());
    CHECK_EQ_INT(svc.catalog().size(), 11);
    CHECK_EQ_INT(svc.manifest().assets().size(), 11);
    CHECK_NEAR(svc.masterVolume(), kMasterMax, 0.0);
    CHECK(svc.provider() != nullptr);
    CHECK(svc.controller() != nullptr);
    CHECK(svc.controller()->hasDuckTrigger("voice_active"));
    const AudioServiceStats initial = svc.stats();
    CHECK(initial.initialized);
    CHECK_EQ_INT(initial.framesRendered, 0);
    CHECK_EQ_INT(initial.renderCalls, 0);
    CHECK_EQ_INT(initial.commandsEnqueued, 0);
    CHECK_EQ_INT(initial.commandsApplied, 0);
    CHECK_EQ_INT(initial.playRequests, 0);
    CHECK_EQ_INT(initial.eventsPending, 0);
    CHECK_EQ_INT(initial.resultsPending, 0);
    CHECK_NEAR(initial.masterVolume, kMasterMax, 0.0);
    CHECK_NEAR(initial.bgmGain, 1.0f, 0.0);
    CHECK_NEAR(initial.sfxGain, 1.0f, 0.0);
    CHECK_NEAR(initial.voiceGain, 1.0f, 0.0);
    CHECK_NEAR(initial.uiGain, 1.0f, 0.0);
    CHECK_NEAR(initial.masterBusGain, 1.0f, 0.0);
    CHECK_EQ_INT(initial.activeBgm, 0);
    CHECK_EQ_INT(initial.activeSe, 0);
    CHECK_EQ_INT(initial.activeVoice, 0);
    CHECK_EQ_INT(initial.activeMixerVoices, 0);

    // A pump with frames == 0 neither counts frames nor render calls.
    svc.render(nullptr, 0);
    const AudioServiceStats pumped = svc.stats();
    CHECK_EQ_INT(pumped.renderCalls, 0);
    CHECK_EQ_INT(pumped.framesRendered, 0);

    AudioServiceConfig again = fixtureConfig();
    err = "stale";
    CHECK(!svc.init(again, &err));
    CHECK(err.find("already initialized") != std::string::npos);
    CHECK(svc.isInitialized());
    CHECK_EQ_INT(svc.catalog().size(), 11);

    svc.shutdown();
    CHECK(!svc.isInitialized());
    CHECK(svc.provider() == nullptr);
    CHECK(svc.controller() == nullptr);
    CHECK_EQ_INT(svc.catalog().size(), 0);
    CHECK(svc.manifest().assets().empty());
    CHECK(!svc.preloadAsset("se/ClickButton"));
    CHECK_EQ_INT(svc.preloadCue("SC_ClickButton"), 0);
    CHECK_EQ_INT(svc.playSe("SC_ClickButton"), 0);
    CHECK(!svc.stats().initialized);

    AudioServiceConfig re = fixtureConfig();
    re.masterVolume = 0.75f;
    err = "stale";
    CHECK(svc.init(re, &err));
    CHECK(err.empty());
    CHECK(svc.isInitialized());
    const AudioServiceStats fresh = svc.stats();
    CHECK(fresh.initialized);
    CHECK_EQ_INT(fresh.framesRendered, 0);
    CHECK_EQ_INT(fresh.renderCalls, 0);
    CHECK_EQ_INT(fresh.commandsEnqueued, 0);
    CHECK_EQ_INT(fresh.commandsApplied, 0);
    CHECK_EQ_INT(fresh.commandsDropped, 0);
    CHECK_EQ_INT(fresh.commandsRejected, 0);
    CHECK_EQ_INT(fresh.playRequests, 0);
    CHECK_EQ_INT(fresh.eventsEnqueued, 0);
    CHECK_EQ_INT(fresh.resultsEnqueued, 0);
    CHECK_NEAR(fresh.masterVolume, 0.75f, 0.0);
    CHECK_NEAR(svc.masterVolume(), 0.75f, 0.0);
    CHECK_EQ_INT(svc.controller()->sePoolCapacity(), 4);
    CHECK_EQ_INT(svc.controller()->sePoolMaxPerCue(), 2);
    svc.shutdown();
  }

  // ---- init with default error pointer (nullptr) and valid SE pool override
  {
    AudioService svc;
    CHECK(svc.init(fixtureConfig()));
    CHECK(svc.isInitialized());
    svc.shutdown();
  }
  {
    AudioService svc;
    AudioServiceConfig cfg = fixtureConfig();
    cfg.overrideSePool = true;
    cfg.sePoolCapacity = 2;
    cfg.sePoolMaxPerCue = 1;
    std::string err;
    CHECK(svc.init(cfg, &err));
    CHECK_EQ_INT(svc.controller()->sePoolCapacity(), 2);
    CHECK_EQ_INT(svc.controller()->sePoolMaxPerCue(), 1);
    AudioRequestId id1 = svc.playSe("SC_ClickButton");
    CHECK(id1 != 0);
    AudioCommandResult r1 = commitAudio(svc, id1);
    CHECK(r1.ok);
    AudioRequestId id2 = svc.playSe("SC_ClickButton");
    CHECK(id2 != 0);
    AudioCommandResult r2 = commitAudio(svc, id2);
    CHECK(!r2.ok);
    CHECK(r2.status == CueStatus::PerCueLimit);
    CHECK_EQ_INT(svc.stats().activeSe, 1);
    svc.shutdown();
  }
}

// ---------------------------------------------------------------------------
// Suite 5: ring saturation, result/event overflow, invalid arguments
// ---------------------------------------------------------------------------

void suiteRingsAndRejection() {
  // ---- 256-entry command ring saturation + full result ring
  {
    FixtureService fs;
    CHECK(fs.ok);
    std::vector<AudioRequestId> ids;
    for (size_t i = 0; i < kAudioServiceCommandCapacity; ++i) {
      const AudioRequestId id = fs.svc.playSe("SC_ClickButton");
      CHECK(id != 0);
      if (!ids.empty()) CHECK(id > ids.back());
      ids.push_back(id);
    }
    CHECK_EQ_INT(fs.svc.stats().commandsEnqueued, kAudioServiceCommandCapacity);
    CHECK_EQ_INT(fs.svc.playSe("SC_ClickButton"), 0);
    CHECK_EQ_INT(fs.svc.stats().commandsDropped, 1);
    // setMasterVolume reverts its desired value when the ring is full.
    CHECK_EQ_INT(fs.svc.setMasterVolume(0.25f), 0);
    CHECK_NEAR(fs.svc.masterVolume(), 1.0f, 0.0);
    CHECK_EQ_INT(fs.svc.stats().commandsDropped, 2);

    // 256 applied commands fill the 256-entry result ring exactly.
    fs.svc.render(nullptr, 0);
    AudioServiceStats s = fs.svc.stats();
    CHECK_EQ_INT(s.commandsApplied, 256);
    CHECK_EQ_INT(s.commandsDropped, 2);
    CHECK_EQ_INT(s.resultsEnqueued, 256);
    CHECK_EQ_INT(s.resultsDropped, 0);
    CHECK_EQ_INT(s.resultsPending, 256);
    CHECK_EQ_INT(s.playRequests, 256);
    CHECK_EQ_INT(s.playOk, 2);
    CHECK_EQ_INT(s.playFailures, 254);
    CHECK_EQ_INT(s.activeSe, 2);
    CHECK_EQ_INT(s.eventsEnqueued, 2);
    CHECK_EQ_INT(s.eventsPending, 2);
    CHECK_EQ_INT(s.renderCalls, 0);
    CHECK_EQ_INT(s.framesRendered, 0);

    // One more command executes, its result is dropped because the ring is full.
    const AudioRequestId extra = fs.svc.playSe("SC_ClickButton");
    CHECK(extra != 0);
    fs.svc.render(nullptr, 0);
    s = fs.svc.stats();
    CHECK_EQ_INT(s.commandsApplied, 257);
    CHECK_EQ_INT(s.resultsEnqueued, 256);
    CHECK_EQ_INT(s.resultsDropped, 1);
    CHECK_EQ_INT(s.resultsPending, 256);
    CHECK_EQ_INT(s.playRequests, 257);

    std::vector<AudioCommandResult> results;
    drainResults(fs.svc, results);
    CHECK_EQ_INT(results.size(), 256);
    CHECK_EQ_INT(fs.svc.stats().resultsPending, 0);
    CHECK_EQ_INT(fs.svc.stats().resultsDropped, 1);

    bool orderOk = results.size() == 256;
    for (size_t i = 0; i < results.size(); ++i) {
      if (results[i].requestId != ids[i] || results[i].kind != AudioCommandKind::PlaySe) {
        orderOk = false;
      }
    }
    CHECK(orderOk);
    CHECK(results.size() >= 3);
    if (results.size() >= 3) {
      CHECK(results[0].ok);
      CHECK(results[0].status == CueStatus::Ok);
      CHECK(results[1].ok);
      CHECK(results[1].status == CueStatus::Ok);
      CHECK(!results[2].ok);
      CHECK(results[2].status == CueStatus::PerCueLimit);
      CHECK(std::string(results[0].resolvedAssetId) == "se/ClickButton");
      CHECK(std::string(results[0].resolvedCueName) == "SC_ClickButton");
    }
    std::vector<AudioServiceEvent> evs;
    drainEvents(fs.svc, evs);
    CHECK_EQ_INT(evs.size(), 2);
    CHECK_EQ_INT(countEventType(evs, CueEventType::SeStarted), 2);
    CHECK_EQ_INT(fs.svc.stats().eventsPending, 0);
  }

  // ---- 512-entry event ring overflow: 520 events emitted without polling
  {
    FixtureService fs;
    CHECK(fs.ok);
    for (int i = 0; i < 260; ++i) {
      CHECK(fs.svc.playSe("SC_ClickButton") != 0);
      CHECK(fs.svc.stopAllSe() != 0);
      fs.svc.render(nullptr, 0);
      AudioCommandResult r;
      int got = 0;
      while (fs.svc.pollResult(r)) ++got;
      CHECK_EQ_INT(got, 2);
    }
    const AudioServiceStats s = fs.svc.stats();
    CHECK_EQ_INT(s.commandsApplied, 520);
    CHECK_EQ_INT(s.playRequests, 260);
    CHECK_EQ_INT(s.playOk, 260);
    CHECK_EQ_INT(s.resultsEnqueued, 520);
    CHECK_EQ_INT(s.resultsDropped, 0);
    CHECK_EQ_INT(s.resultsPending, 0);
    CHECK_EQ_INT(s.eventsEnqueued, 512);
    CHECK_EQ_INT(s.eventsDropped, 8);
    CHECK_EQ_INT(s.eventsPending, 512);
    CHECK_EQ_INT(s.activeSe, 0);

    std::vector<AudioServiceEvent> evs;
    drainEvents(fs.svc, evs);
    CHECK_EQ_INT(evs.size(), 512);
    CHECK_EQ_INT(countEventType(evs, CueEventType::SeStarted), 256);
    CHECK_EQ_INT(countEventType(evs, CueEventType::SeStopped), 256);
    CHECK_EQ_INT(fs.svc.stats().eventsPending, 0);
    CHECK(findEvent(evs, CueEventType::SeStarted, 0, false) != nullptr);
  }

  // ---- invalid arguments are rejected at the API boundary (return 0, no ring)
  {
    FixtureService fs;
    CHECK(fs.ok);
    const float nan = std::numeric_limits<float>::quiet_NaN();
    const float inf = std::numeric_limits<float>::infinity();
    const std::string tooLong(64, 'a');
    uint64_t rejected = 0;

    CHECK_EQ_INT(fs.svc.playAsset(""), 0);
    ++rejected;
    CHECK_EQ_INT(fs.svc.playBgm(""), 0);
    ++rejected;
    CHECK_EQ_INT(fs.svc.playSe(""), 0);
    ++rejected;
    CHECK_EQ_INT(fs.svc.playVoice(""), 0);
    ++rejected;
    CHECK_EQ_INT(fs.svc.playSe(tooLong), 0);
    ++rejected;
    CHECK_EQ_INT(fs.svc.playAsset(tooLong), 0);
    ++rejected;

    CHECK_EQ_INT(fs.svc.setMasterVolume(nan), 0);
    ++rejected;
    CHECK_EQ_INT(fs.svc.setMasterVolume(inf), 0);
    ++rejected;
    CHECK_EQ_INT(fs.svc.setBusGain(BusId::SFX, nan), 0);
    ++rejected;
    CHECK_EQ_INT(fs.svc.setBusGain(static_cast<BusId>(99), 0.5f), 0);
    ++rejected;
    CHECK_EQ_INT(fs.svc.setBusMuted(static_cast<BusId>(99), true), 0);
    ++rejected;
    CHECK_EQ_INT(fs.svc.setSoundClassGain("SC_Nope", 0.5f), 0);
    ++rejected;
    CHECK_EQ_INT(fs.svc.setSoundClassGain("SC_SE", inf), 0);
    ++rejected;
    CHECK_EQ_INT(fs.svc.setSoundClassGain("", 0.5f), 0);
    ++rejected;
    CHECK_EQ_INT(fs.svc.setSoundClassMuted("SC_Nope", true), 0);
    ++rejected;
    CHECK_EQ_INT(fs.svc.setSoundClassMuted("", true), 0);
    ++rejected;
    CHECK_EQ_INT(fs.svc.setDuckTrigger("", BusId::SFX, 0.5f, 1, 10.0f, 10.0f), 0);
    ++rejected;
    CHECK_EQ_INT(fs.svc.setDuckTrigger(tooLong, BusId::SFX, 0.5f, 1, 10.0f, 10.0f), 0);
    ++rejected;
    CHECK_EQ_INT(fs.svc.setDuckTrigger("t", static_cast<BusId>(99), 0.5f, 1, 10.0f, 10.0f), 0);
    ++rejected;
    CHECK_EQ_INT(fs.svc.setDuckTrigger("t", BusId::SFX, nan, 1, 10.0f, 10.0f), 0);
    ++rejected;
    CHECK_EQ_INT(fs.svc.setDuckTrigger("t", BusId::SFX, 0.5f, 1, nan, 10.0f), 0);
    ++rejected;
    CHECK_EQ_INT(fs.svc.setDuckTrigger("t", BusId::SFX, 0.5f, 1, 10.0f, inf), 0);
    ++rejected;
    CHECK_EQ_INT(fs.svc.setDuckTriggerActive("", true), 0);
    ++rejected;
    CHECK_EQ_INT(fs.svc.setDuckTriggerActive(tooLong, true), 0);
    ++rejected;
    CHECK_EQ_INT(fs.svc.clearDuckTrigger(""), 0);
    ++rejected;
    CHECK_EQ_INT(fs.svc.clearDuckTrigger(tooLong), 0);
    ++rejected;

    AudioServiceStats s = fs.svc.stats();
    CHECK_EQ_INT(s.commandsRejected, rejected);
    CHECK_EQ_INT(s.commandsEnqueued, 0);
    CHECK_EQ_INT(s.commandsApplied, 0);
    CHECK_EQ_INT(s.commandsDropped, 0);
    CHECK_EQ_INT(s.resultsPending, 0);
    CHECK_EQ_INT(s.eventsPending, 0);
    CHECK_NEAR(fs.svc.masterVolume(), 1.0f, 0.0);

    // A 63-character target passes the API boundary and fails on resolution.
    const AudioRequestId maxId = fs.svc.playSe(std::string(63, 'a'));
    CHECK(maxId != 0);
    const AudioCommandResult r = commitAudio(fs.svc, maxId);
    CHECK(!r.ok);
    CHECK(r.status == CueStatus::CueNotFound);
    CHECK_EQ_INT(fs.svc.stats().playFailures, 1);
    CHECK_EQ_INT(fs.svc.stats().playRequests, 1);
    CHECK_EQ_INT(fs.svc.stats().commandsRejected, rejected);
  }
}

// ---------------------------------------------------------------------------
// Suite 6: BGM streaming, fades, loop/once, crossfade, pause, routing
// ---------------------------------------------------------------------------

void suiteBgm() {
  // ---- default fade-in (100 ms), streaming loop, stop, idle stop
  {
    FixtureService fs;
    CHECK(fs.ok);
    PlayOptions opts;
    opts.loop = LoopMode::ForceLoop; // SC_LoopBgm is mode=once; force looping
    std::vector<AudioServiceEvent> startEvents;
    const AudioRequestId req = fs.svc.playBgm("SC_LoopBgm", opts);
    CHECK(req != 0);
    const AudioCommandResult r = commitAudio(fs.svc, req, &startEvents);
    CHECK(r.ok);
    CHECK(r.kind == AudioCommandKind::PlayBgm);
    CHECK(r.status == CueStatus::Ok);
    CHECK(r.slot == BgmSlot::A);
    CHECK(r.playbackId != 0);
    CHECK(r.mixerVoice != kInvalidVoiceHandle);
    CHECK(std::string(r.resolvedAssetId) == "bgm/LoopBgm");
    CHECK(std::string(r.resolvedCueName) == "SC_LoopBgm");
    const AudioServiceEvent* started =
        findEvent(startEvents, CueEventType::BgmStarted, r.playbackId, true);
    CHECK(started != nullptr);
    if (started != nullptr) {
      CHECK(std::string(started->assetId) == "bgm/LoopBgm");
      CHECK(std::string(started->cueName) == "SC_LoopBgm");
      CHECK(started->slot == BgmSlot::A);
    }
    CHECK_EQ_INT(countEventType(startEvents, CueEventType::BgmStarted), 1);
    AudioServiceStats st = fs.svc.stats();
    CHECK_EQ_INT(st.playRequests, 1);
    CHECK_EQ_INT(st.playOk, 1);
    CHECK_EQ_INT(st.playFailures, 0);
    CHECK_EQ_INT(st.activeBgm, 1);
    CHECK_EQ_INT(st.activeMixerVoices, 1);
    CHECK_EQ_INT(st.renderCalls, 0);

    RenderLog log;
    renderCollect(fs.svc, 4800, 64, log);
    CHECK_EQ_INT(log.samples.size(), 4800 * 2);
    CHECK_RANGE(log.samples, 0, 64, kMono16384 * (64.0 / 4800.0),
                kMono16384 * (64.0 / 4800.0), 1e-6);
    CHECK_RANGE(log.samples, 64, 128, kMono16384 * (128.0 / 4800.0),
                kMono16384 * (128.0 / 4800.0), 1e-6);
    CHECK_RANGE(log.samples, 4736, 4800, kMono16384, kMono16384, 1e-6);
    CHECK_EQ_INT(countEventType(log.events, CueEventType::BgmFinished), 0);
    CHECK_EQ_INT(countEventType(log.events, CueEventType::BgmStopped), 0);
    st = fs.svc.stats();
    CHECK_EQ_INT(st.activeBgm, 1);
    CHECK_EQ_INT(st.framesRendered, 4800);
    CHECK_EQ_INT(st.renderCalls, 75);
    CHECK_NEAR(st.bgmGain, 1.0f, 1e-6);
    const BgmSlotStatus slotStatus = fs.svc.controller()->bgmStatus(BgmSlot::A);
    CHECK(slotStatus.state == BgmSlotState::Playing);
    CHECK_NEAR(slotStatus.currentGain, 1.0f, 1e-6);
    CHECK(!slotStatus.once);
    CHECK(!slotStatus.hasOutgoing);
    CHECK_EQ_INT(fs.svc.controller()->frameClock(), 4800);
    const AssetRegistryAudioProviderStats pst = fs.svc.providerStats();
    CHECK(pst.streamRewinds >= 1);
    CHECK_EQ_INT(pst.streamChunkErrors, 0);

    const AudioRequestId stopReq = fs.svc.stopBgm(BgmSlot::A, 0.0f);
    CHECK(stopReq != 0);
    std::vector<AudioServiceEvent> stopEvents;
    const AudioCommandResult sr = commitAudio(fs.svc, stopReq, &stopEvents);
    CHECK(sr.ok);
    CHECK(sr.kind == AudioCommandKind::StopBgm);
    const AudioServiceEvent* stopped =
        findEvent(stopEvents, CueEventType::BgmStopped, r.playbackId, true);
    CHECK(stopped != nullptr);
    if (stopped != nullptr) CHECK(stopped->slot == BgmSlot::A);
    CHECK_EQ_INT(fs.svc.stats().activeBgm, 0);
    CHECK_EQ_INT(fs.svc.stats().activeMixerVoices, 0);
    RenderLog silent;
    renderCollect(fs.svc, 64, 64, silent);
    CHECK_RANGE(silent.samples, 0, 64, 0.0, 0.0, 0.0);

    const AudioRequestId idleStop = fs.svc.stopBgm(BgmSlot::A, 0.0f);
    CHECK(idleStop != 0);
    const AudioCommandResult isr = commitAudio(fs.svc, idleStop);
    CHECK(!isr.ok);
    CHECK(isr.status == CueStatus::InvalidArgument);
  }

  // ---- one-shot BGM natural finish and BgmFinished event
  {
    FixtureService fs;
    CHECK(fs.ok);
    PlayOptions opts;
    opts.fadeInMs = 0.0f;
    opts.loop = LoopMode::Once;
    const AudioRequestId req = fs.svc.playBgm("SC_BgmOnce", opts);
    CHECK(req != 0);
    const AudioCommandResult r = commitAudio(fs.svc, req);
    CHECK(r.ok);
    CHECK(r.slot == BgmSlot::A);
    CHECK(std::string(r.resolvedAssetId) == "bgm/BgmOnce");
    CHECK(std::string(r.resolvedCueName) == "SC_BgmOnce");
    CHECK(fs.svc.controller()->bgmStatus(BgmSlot::A).once);

    RenderLog log;
    renderCollect(fs.svc, 1600, 64, log);
    CHECK_RANGE(log.samples, 0, 1472, kMono8192, kMono8192, 1e-6);
    CHECK_RANGE(log.samples, 1472, 1500, kMono8192, kMono8192, 1e-6);
    CHECK_RANGE(log.samples, 1500, 1600, 0.0, 0.0, 0.0);
    const AudioServiceEvent* fin =
        findEvent(log.events, CueEventType::BgmFinished, r.playbackId, true);
    CHECK(fin != nullptr);
    if (fin != nullptr) {
      CHECK_EQ_INT(fin->frame, 1536);
      CHECK(fin->slot == BgmSlot::A);
      CHECK(std::string(fin->assetId) == "bgm/BgmOnce");
      CHECK(std::string(fin->cueName) == "SC_BgmOnce");
    }
    CHECK_EQ_INT(countEventType(log.events, CueEventType::BgmFinished), 1);
    CHECK_EQ_INT(countEventType(log.events, CueEventType::BgmStopped), 0);
    CHECK_EQ_INT(fs.svc.stats().activeBgm, 0);
    CHECK_EQ_INT(fs.svc.stats().activeMixerVoices, 0);
    CHECK(fs.svc.controller()->bgmStatus(BgmSlot::A).state == BgmSlotState::Idle);
    CHECK_EQ_INT(fs.svc.providerStats().streamRewinds, 0);
  }

  // ---- 400 ms crossfade: outgoing fade-out, incoming fade / volume, BgmStopped
  {
    FixtureService fs;
    CHECK(fs.ok);
    PlayOptions o1;
    o1.loop = LoopMode::ForceLoop;
    o1.fadeInMs = 0.0f;
    const AudioRequestId id1 = fs.svc.playBgm("SC_LoopBgm", o1);
    CHECK(id1 != 0);
    const AudioCommandResult r1 = commitAudio(fs.svc, id1);
    CHECK(r1.ok);
    CHECK(r1.slot == BgmSlot::A);
    RenderLog pre;
    renderCollect(fs.svc, 64, 64, pre);
    CHECK_RANGE(pre.samples, 0, 64, kMono16384, kMono16384, 1e-6);

    PlayOptions o2;
    o2.loop = LoopMode::ForceLoop;
    o2.fadeInMs = 0.0f;
    o2.volume = 0.5f;
    const AudioRequestId id2 = fs.svc.playBgm("bgm/LoopBgm", o2);
    CHECK(id2 != 0);
    std::vector<AudioServiceEvent> ev2;
    const AudioCommandResult r2 = commitAudio(fs.svc, id2, &ev2);
    CHECK(r2.ok);
    CHECK(r2.kind == AudioCommandKind::PlayBgm);
    CHECK(r2.slot == BgmSlot::B);
    CHECK(std::string(r2.resolvedAssetId) == "bgm/LoopBgm");
    CHECK(std::string(r2.resolvedCueName).empty());
    CHECK(findEvent(ev2, CueEventType::BgmStarted, r2.playbackId, true) != nullptr);
    CHECK_EQ_INT(fs.svc.stats().activeBgm, 1);
    CHECK_EQ_INT(fs.svc.stats().activeMixerVoices, 2);
    CHECK(fs.svc.controller()->bgmStatus(BgmSlot::A).hasOutgoing);
    CHECK(fs.svc.controller()->bgmStatus(BgmSlot::A).state == BgmSlotState::Idle);
    CHECK(fs.svc.controller()->bgmStatus(BgmSlot::B).state == BgmSlotState::Playing);

    RenderLog fade;
    appendRender(fs.svc, 19360, 64, fade); // absolute frames 64..19424
    CHECK_EQ_INT(fade.samples.size(), 19360 * 2);
    // absolute [64,128): old outgoing elapsed 64/19200, new current at 0.5.
    const double sumAt64 = kMono16384 * (1.0 - 64.0 / 19200.0) + kMono16384 * 0.5;
    CHECK_RANGE(fade.samples, 0, 64, sumAt64, sumAt64, 1e-6);
    // absolute [9600,9664): old at 0.5 + new at 0.5 -> full 16384 source level.
    CHECK_RANGE(fade.samples, 9536, 9600, kMono16384, kMono16384, 1e-6);
    // absolute [19136,19200): old at 1/300, new at 0.5.
    const double sumNearEnd = kMono16384 * (64.0 / 19200.0) + kMono16384 * 0.5;
    CHECK_RANGE(fade.samples, 19072, 19136, sumNearEnd, sumNearEnd, 1e-6);
    // absolute [19200,19424): outgoing stopped; only the new track at 0.5 remains.
    CHECK_RANGE(fade.samples, 19136, 19360, kMono8192, kMono8192, 1e-6);
    const AudioServiceEvent* stopped =
        findEvent(fade.events, CueEventType::BgmStopped, r1.playbackId, true);
    CHECK(stopped != nullptr);
    if (stopped != nullptr) {
      CHECK_EQ_INT(stopped->frame, 19200);
      CHECK(stopped->slot == BgmSlot::A);
      CHECK(std::string(stopped->assetId) == "bgm/LoopBgm");
      CHECK(std::string(stopped->cueName) == "SC_LoopBgm");
    }
    CHECK_EQ_INT(countEventType(fade.events, CueEventType::BgmStopped), 1);
    CHECK_EQ_INT(countEventType(fade.events, CueEventType::BgmFinished), 0);
    CHECK(!fs.svc.controller()->bgmStatus(BgmSlot::A).hasOutgoing);
    CHECK(fs.svc.controller()->bgmStatus(BgmSlot::A).state == BgmSlotState::Idle);
    CHECK(fs.svc.controller()->bgmStatus(BgmSlot::B).state == BgmSlotState::Playing);
    CHECK_EQ_INT(fs.svc.stats().activeBgm, 1);
    CHECK_EQ_INT(fs.svc.stats().activeMixerVoices, 1);
  }

  // ---- crossfade=false replacement, explicit slot, stopAllBgm(0)
  {
    FixtureService fs;
    CHECK(fs.ok);
    PlayOptions o1;
    o1.loop = LoopMode::ForceLoop;
    o1.fadeInMs = 0.0f;
    const AudioRequestId id1 = fs.svc.playBgm("SC_LoopBgm", o1);
    CHECK(id1 != 0);
    const AudioCommandResult r1 = commitAudio(fs.svc, id1);
    CHECK(r1.ok);
    CHECK(r1.slot == BgmSlot::A);
    RenderLog l1;
    renderCollect(fs.svc, 64, 64, l1);
    CHECK_RANGE(l1.samples, 0, 64, kMono16384, kMono16384, 1e-6);

    PlayOptions o2;
    o2.loop = LoopMode::ForceLoop;
    o2.fadeInMs = 0.0f;
    o2.crossfade = false;
    o2.slot = BgmSlot::B;
    o2.volume = 0.5f;
    const AudioRequestId id2 = fs.svc.playBgm("bgm/LoopBgm", o2);
    CHECK(id2 != 0);
    std::vector<AudioServiceEvent> ev;
    const AudioCommandResult r2 = commitAudio(fs.svc, id2, &ev);
    CHECK(r2.ok);
    CHECK(r2.slot == BgmSlot::B);
    const AudioServiceEvent* st1 =
        findEvent(ev, CueEventType::BgmStopped, r1.playbackId, true);
    const AudioServiceEvent* st2 =
        findEvent(ev, CueEventType::BgmStarted, r2.playbackId, true);
    CHECK(st1 != nullptr);
    CHECK(st2 != nullptr);
    if (st1 != nullptr) {
      CHECK(st1->slot == BgmSlot::A);
      CHECK_EQ_INT(st1->frame, 64);
    }
    CHECK_EQ_INT(countEventType(ev, CueEventType::BgmStopped), 1);
    CHECK_EQ_INT(countEventType(ev, CueEventType::BgmStarted), 1);
    CHECK_EQ_INT(fs.svc.stats().activeBgm, 1);
    CHECK_EQ_INT(fs.svc.stats().activeMixerVoices, 1);
    RenderLog l2;
    renderCollect(fs.svc, 64, 64, l2);
    CHECK_RANGE(l2.samples, 0, 64, kMono8192, kMono8192, 1e-6);
    CHECK(fs.svc.controller()->bgmStatus(BgmSlot::A).state == BgmSlotState::Idle);
    CHECK(fs.svc.controller()->bgmStatus(BgmSlot::B).state == BgmSlotState::Playing);

    const AudioRequestId stopAll = fs.svc.stopAllBgm(0.0f);
    CHECK(stopAll != 0);
    std::vector<AudioServiceEvent> stopEv;
    const AudioCommandResult sar = commitAudio(fs.svc, stopAll, &stopEv);
    CHECK(sar.ok);
    CHECK(sar.kind == AudioCommandKind::StopAllBgm);
    CHECK(findEvent(stopEv, CueEventType::BgmStopped, r2.playbackId, true) != nullptr);
    CHECK_EQ_INT(fs.svc.stats().activeBgm, 0);
    RenderLog silent;
    renderCollect(fs.svc, 64, 64, silent);
    CHECK_RANGE(silent.samples, 0, 64, 0.0, 0.0, 0.0);
  }

  // ---- pause/resume and pause during fade-in (fade progress frozen)
  {
    FixtureService fs;
    CHECK(fs.ok);
    PlayOptions o;
    o.loop = LoopMode::ForceLoop;
    o.fadeInMs = 0.0f;
    const AudioRequestId id = fs.svc.playBgm("SC_LoopBgm", o);
    CHECK(id != 0);
    CHECK(commitAudio(fs.svc, id).ok);
    RenderLog a;
    renderCollect(fs.svc, 128, 64, a);
    CHECK_RANGE(a.samples, 0, 128, kMono16384, kMono16384, 1e-6);

    const AudioRequestId pauseReq = fs.svc.setBgmPaused(BgmSlot::A, true);
    CHECK(pauseReq != 0);
    const AudioCommandResult pr = commitAudio(fs.svc, pauseReq);
    CHECK(pr.ok);
    CHECK(pr.kind == AudioCommandKind::SetBgmPaused);
    BgmSlotStatus ps = fs.svc.controller()->bgmStatus(BgmSlot::A);
    CHECK(ps.state == BgmSlotState::Paused);
    CHECK(ps.paused);
    CHECK_NEAR(ps.currentGain, 0.0f, 0.0);
    RenderLog silent;
    renderCollect(fs.svc, 128, 64, silent);
    CHECK_RANGE(silent.samples, 0, 128, 0.0, 0.0, 0.0);
    CHECK_EQ_INT(fs.svc.controller()->frameClock(), 256);
    CHECK_EQ_INT(fs.svc.stats().activeBgm, 1);

    const AudioRequestId resumeReq = fs.svc.setBgmPaused(BgmSlot::A, false);
    CHECK(resumeReq != 0);
    CHECK(commitAudio(fs.svc, resumeReq).ok);
    RenderLog resumed;
    renderCollect(fs.svc, 64, 64, resumed);
    CHECK_RANGE(resumed.samples, 0, 64, kMono16384, kMono16384, 1e-6);
    CHECK(fs.svc.controller()->bgmStatus(BgmSlot::A).state == BgmSlotState::Playing);

    const AudioRequestId badSlot = fs.svc.setBgmPaused(BgmSlot::B, true);
    CHECK(badSlot != 0);
    const AudioCommandResult bsr = commitAudio(fs.svc, badSlot);
    CHECK(!bsr.ok);
    CHECK(bsr.status == CueStatus::InvalidArgument);
  }
  {
    FixtureService fs;
    CHECK(fs.ok);
    PlayOptions o;
    o.loop = LoopMode::ForceLoop; // default 100 ms fade-in
    const AudioRequestId id = fs.svc.playBgm("SC_LoopBgm", o);
    CHECK(id != 0);
    CHECK(commitAudio(fs.svc, id).ok);
    RenderLog pre;
    renderCollect(fs.svc, 64, 64, pre);
    CHECK_RANGE(pre.samples, 0, 64, kMono16384 * (64.0 / 4800.0),
                kMono16384 * (64.0 / 4800.0), 1e-6);
    const AudioRequestId pauseReq = fs.svc.setBgmPaused(BgmSlot::A, true);
    CHECK(pauseReq != 0);
    CHECK(commitAudio(fs.svc, pauseReq).ok);
    RenderLog paused;
    renderCollect(fs.svc, 128, 64, paused);
    CHECK_RANGE(paused.samples, 0, 128, 0.0, 0.0, 0.0);
    CHECK_NEAR(fs.svc.controller()->bgmStatus(BgmSlot::A).currentGain, 0.0f, 0.0);
    const AudioRequestId resumeReq = fs.svc.setBgmPaused(BgmSlot::A, false);
    CHECK(resumeReq != 0);
    CHECK(commitAudio(fs.svc, resumeReq).ok);
    RenderLog after;
    renderCollect(fs.svc, 64, 64, after);
    // Fade elapsed stayed at 64 during the pause; the next boundary advances to 128.
    CHECK_RANGE(after.samples, 0, 64, kMono16384 * (128.0 / 4800.0),
                kMono16384 * (128.0 / 4800.0), 1e-6);
  }

  // ---- category routing
  {
    FixtureService fs;
    CHECK(fs.ok);
    AudioRequestId a = fs.svc.playBgm("se/ClickButton");
    CHECK(a != 0);
    AudioCommandResult ra = commitAudio(fs.svc, a);
    CHECK(!ra.ok);
    CHECK(ra.status == CueStatus::WrongCategory);
    CHECK_EQ_INT(fs.svc.stats().activeBgm, 0);

    AudioRequestId b = fs.svc.playSe("SC_LoopBgm");
    CHECK(b != 0);
    AudioCommandResult rb = commitAudio(fs.svc, b);
    CHECK(!rb.ok);
    CHECK(rb.status == CueStatus::WrongCategory);

    AudioRequestId c = fs.svc.playVoice("se/ClickButton");
    CHECK(c != 0);
    AudioCommandResult rc = commitAudio(fs.svc, c);
    CHECK(!rc.ok);
    CHECK(rc.status == CueStatus::WrongCategory);

    AudioRequestId d = fs.svc.playAsset("SC_ClickButton");
    CHECK(d != 0);
    std::vector<AudioServiceEvent> ev;
    AudioCommandResult rd = commitAudio(fs.svc, d, &ev);
    CHECK(rd.ok);
    CHECK(rd.kind == AudioCommandKind::PlayAsset);
    CHECK(std::string(rd.resolvedAssetId) == "se/ClickButton");
    CHECK(findEvent(ev, CueEventType::SeStarted, rd.playbackId, true) != nullptr);
    CHECK_EQ_INT(fs.svc.stats().activeSe, 1);
    CHECK_EQ_INT(fs.svc.stats().playRequests, 4);
    CHECK_EQ_INT(fs.svc.stats().playOk, 1);
    CHECK_EQ_INT(fs.svc.stats().playFailures, 3);
  }
}

// ---------------------------------------------------------------------------
// Suite 7: SE runtime (render, resample, loop, pan, pool, failure classes)
// ---------------------------------------------------------------------------

const AudioCommandResult* findResultById(const std::vector<AudioCommandResult>& results,
                                         AudioRequestId id) {
  for (const AudioCommandResult& r : results) {
    if (r.requestId == id) return &r;
  }
  return nullptr;
}

bool allInt16Equal(const int16_t* pcm, size_t frames, int16_t expectedLeft,
                   int16_t expectedRight) {
  for (size_t i = 0; i < frames; ++i) {
    if (pcm[i * 2] != expectedLeft || pcm[i * 2 + 1] != expectedRight) return false;
  }
  return true;
}

void suiteSeRuntime() {
  // ---- one-shot 48 kHz stereo click: render, natural finish, SeFinished
  {
    FixtureService fs;
    CHECK(fs.ok);
    const AudioRequestId req = fs.svc.playSe("SC_ClickButton");
    CHECK(req != 0);
    std::vector<AudioServiceEvent> ev;
    const AudioCommandResult r = commitAudio(fs.svc, req, &ev);
    CHECK(r.ok);
    CHECK(r.kind == AudioCommandKind::PlaySe);
    CHECK(r.status == CueStatus::Ok);
    CHECK(r.playbackId != 0);
    CHECK(r.mixerVoice != kInvalidVoiceHandle);
    CHECK(r.variantIndex == 0);
    CHECK(std::string(r.resolvedAssetId) == "se/ClickButton");
    CHECK(std::string(r.resolvedCueName) == "SC_ClickButton");
    const AudioServiceEvent* started =
        findEvent(ev, CueEventType::SeStarted, r.playbackId, true);
    CHECK(started != nullptr);
    if (started != nullptr) {
      CHECK(std::string(started->assetId) == "se/ClickButton");
      CHECK(std::string(started->cueName) == "SC_ClickButton");
    }

    RenderLog log;
    renderCollect(fs.svc, 576, 64, log); // 9 quanta: boundary 512 is processed
    CHECK_RANGE(log.samples, 0, 480, kClickL, kClickR, 1e-6);
    CHECK_RANGE(log.samples, 480, 576, 0.0, 0.0, 0.0);
    const AudioServiceEvent* fin =
        findEvent(log.events, CueEventType::SeFinished, r.playbackId, true);
    CHECK(fin != nullptr);
    if (fin != nullptr) {
      CHECK_EQ_INT(fin->frame, 512);
      CHECK(std::string(fin->assetId) == "se/ClickButton");
      CHECK(std::string(fin->cueName) == "SC_ClickButton");
    }
    CHECK_EQ_INT(countEventType(log.events, CueEventType::SeFinished), 1);
    CHECK_EQ_INT(countEventType(log.events, CueEventType::SeStopped), 0);
    const AudioServiceStats st = fs.svc.stats();
    CHECK_EQ_INT(st.activeSe, 0);
    CHECK_EQ_INT(st.activeMixerVoices, 0);
    CHECK_EQ_INT(st.framesRendered, 576);
    CHECK_EQ_INT(st.renderCalls, 9);
    CHECK_EQ_INT(fs.svc.controller()->stats().seFinished, 1);
    CHECK_EQ_INT(fs.svc.controller()->stats().seStarted, 1);
    CHECK_EQ_INT(fs.svc.controller()->stats().seStolen, 0);
  }

  // ---- stereo volume + pan (balance): pan=+1 silences left, pan=-1 right
  {
    FixtureService s1;
    CHECK(s1.ok);
    PlayOptions opts;
    opts.volume = 0.5f;
    opts.pan = 1.0f;
    const AudioRequestId req = s1.svc.playSe("SC_ClickButton", opts);
    CHECK(req != 0);
    const AudioCommandResult r = commitAudio(s1.svc, req);
    CHECK(r.ok);
    RenderLog log;
    renderCollect(s1.svc, 64, 64, log);
    CHECK_RANGE(log.samples, 0, 64, 0.0, kClickR * 0.5, 1e-6);
  }
  {
    FixtureService s2;
    CHECK(s2.ok);
    PlayOptions opts;
    opts.volume = 0.5f;
    opts.pan = -1.0f;
    const AudioRequestId req = s2.svc.playSe("SC_ClickButton", opts);
    CHECK(req != 0);
    CHECK(commitAudio(s2.svc, req).ok);
    RenderLog log;
    renderCollect(s2.svc, 64, 64, log);
    CHECK_RANGE(log.samples, 0, 64, kClickL * 0.5, 0.0, 1e-6);
  }

  // ---- mono ME constant-power panning: center, hard right, hard left
  {
    FixtureService fs;
    CHECK(fs.ok);
    PlayOptions center;
    AudioRequestId req = fs.svc.playSe("SC_Me", center);
    CHECK(req != 0);
    AudioCommandResult r = commitAudio(fs.svc, req);
    CHECK(r.ok);
    CHECK(std::string(r.resolvedAssetId) == "me/Me001");
    RenderLog log;
    renderCollect(fs.svc, 64, 64, log);
    CHECK_RANGE(log.samples, 0, 64, kMono8192 * kCenterGain, kMono8192 * kCenterGain, 1e-6);

    CHECK(commitAudio(fs.svc, fs.svc.stopAllSe()).ok);
    PlayOptions right;
    right.pan = 1.0f;
    req = fs.svc.playSe("SC_Me", right);
    CHECK(req != 0);
    CHECK(commitAudio(fs.svc, req).ok);
    renderCollect(fs.svc, 64, 64, log);
    CHECK_RANGE(log.samples, 0, 64, 0.0, kMono8192, 1e-6);

    CHECK(commitAudio(fs.svc, fs.svc.stopAllSe()).ok);
    PlayOptions left;
    left.pan = -1.0f;
    req = fs.svc.playSe("SC_Me", left);
    CHECK(req != 0);
    CHECK(commitAudio(fs.svc, req).ok);
    renderCollect(fs.svc, 64, 64, log);
    CHECK_RANGE(log.samples, 0, 64, kMono8192, 0.0, 1e-6);
  }

  // ---- 44.1 kHz -> 48 kHz resampling via variant index; out-of-range index
  {
    FixtureService fs;
    CHECK(fs.ok);
    PlayOptions opts;
    opts.variantIndex = static_cast<size_t>(1);
    const AudioRequestId req = fs.svc.playSe("SC_ClickVariants", opts);
    CHECK(req != 0);
    std::vector<AudioServiceEvent> ev;
    const AudioCommandResult r = commitAudio(fs.svc, req, &ev);
    CHECK(r.ok);
    CHECK(r.variantIndex == 1);
    CHECK(std::string(r.resolvedAssetId) == "se/YourMemoOpen");
    CHECK(std::string(r.resolvedCueName) == "SC_ClickVariants");
    CHECK(findEvent(ev, CueEventType::SeStarted, r.playbackId, true) != nullptr);

    RenderLog log;
    renderCollect(fs.svc, 576, 64, log);
    CHECK_RANGE(log.samples, 0, 480, kMono16384, kMono16384, 1e-6);
    CHECK_RANGE(log.samples, 481, 576, 0.0, 0.0, 0.0);
    const double frame480L = static_cast<double>(log.samples[480 * 2]);
    const double frame480R = static_cast<double>(log.samples[480 * 2 + 1]);
    CHECK((frame480L == 0.0 && frame480R == 0.0) ||
          (std::fabs(frame480L - kMono16384) < 1e-6 && std::fabs(frame480R - kMono16384) < 1e-6));
    const AudioServiceEvent* fin =
        findEvent(log.events, CueEventType::SeFinished, r.playbackId, true);
    CHECK(fin != nullptr);
    if (fin != nullptr) CHECK_EQ_INT(fin->frame, 512);
    CHECK_EQ_INT(fs.svc.stats().activeSe, 0);

    PlayOptions bad;
    bad.variantIndex = static_cast<size_t>(2);
    const AudioRequestId badReq = fs.svc.playSe("SC_ClickVariants", bad);
    CHECK(badReq != 0);
    const AudioCommandResult br = commitAudio(fs.svc, badReq);
    CHECK(!br.ok);
    CHECK(br.status == CueStatus::InvalidArgument);
  }

  // ---- per-cue concurrency limit (maxPerCue=2), cue-name and asset-ID keys
  {
    FixtureService fs;
    CHECK(fs.ok);
    const AudioRequestId a = fs.svc.playSe("SC_ClickButton");
    const AudioRequestId b = fs.svc.playSe("SC_ClickButton");
    const AudioRequestId c = fs.svc.playSe("SC_ClickButton");
    const AudioRequestId d = fs.svc.playSe("se/ClickButton");
    const AudioRequestId e = fs.svc.playSe("se/ClickButton");
    const AudioRequestId f = fs.svc.playSe("se/ClickButton");
    CHECK(a != 0 && b != 0 && c != 0 && d != 0 && e != 0 && f != 0);
    fs.svc.render(nullptr, 0);
    std::vector<AudioCommandResult> results;
    drainResults(fs.svc, results);
    CHECK_EQ_INT(results.size(), 6);
    const AudioCommandResult* ra = findResultById(results, a);
    const AudioCommandResult* rb = findResultById(results, b);
    const AudioCommandResult* rc = findResultById(results, c);
    const AudioCommandResult* rd = findResultById(results, d);
    const AudioCommandResult* re = findResultById(results, e);
    const AudioCommandResult* rf = findResultById(results, f);
    CHECK(ra != nullptr && ra->ok);
    CHECK(rb != nullptr && rb->ok);
    CHECK(rc != nullptr && !rc->ok && rc->status == CueStatus::PerCueLimit);
    CHECK(rd != nullptr && rd->ok);
    CHECK(re != nullptr && re->ok);
    CHECK(rf != nullptr && !rf->ok && rf->status == CueStatus::PerCueLimit);
    CHECK_EQ_INT(fs.svc.stats().activeSe, 4);
    CHECK_EQ_INT(fs.svc.controller()->stats().perCueRejects, 2);

    std::vector<AudioServiceEvent> stopEvents;
    const AudioRequestId stopAll = fs.svc.stopAllSe();
    CHECK(stopAll != 0);
    const AudioCommandResult sr = commitAudio(fs.svc, stopAll, &stopEvents);
    CHECK(sr.ok);
    CHECK(sr.kind == AudioCommandKind::StopAllSe);
    CHECK_EQ_INT(countEventType(stopEvents, CueEventType::SeStopped), 4);
    CHECK_EQ_INT(fs.svc.stats().activeSe, 0);
    CHECK_EQ_INT(fs.svc.stats().activeMixerVoices, 0);

    // stopping an unknown SE playback id fails
    const AudioRequestId unknown = fs.svc.stopSe(999999, 0.0f);
    CHECK(unknown != 0);
    const AudioCommandResult ur = commitAudio(fs.svc, unknown);
    CHECK(!ur.ok);
    CHECK(ur.status == CueStatus::InvalidArgument);
  }

  // ---- loop SE: Auto loops, Once finishes, ForceLoop loops a one-shot
  {
    FixtureService fs;
    CHECK(fs.ok);
    const AudioRequestId req = fs.svc.playSe("se/ExpGauge_Loop");
    CHECK(req != 0);
    const AudioCommandResult r = commitAudio(fs.svc, req);
    CHECK(r.ok);
    CHECK(std::string(r.resolvedAssetId) == "se/ExpGauge_Loop");
    RenderLog log;
    renderCollect(fs.svc, 1024, 64, log);
    CHECK_RANGE(log.samples, 0, 1024, kMono8192 * kCenterGain, kMono8192 * kCenterGain, 1e-6);
    CHECK_EQ_INT(countEventType(log.events, CueEventType::SeFinished), 0);
    CHECK_EQ_INT(fs.svc.stats().activeSe, 1);

    std::vector<AudioServiceEvent> stopEv;
    const AudioRequestId stopReq = fs.svc.stopSe(r.playbackId, 0.0f);
    CHECK(stopReq != 0);
    const AudioCommandResult sres = commitAudio(fs.svc, stopReq, &stopEv);
    CHECK(sres.ok);
    CHECK(findEvent(stopEv, CueEventType::SeStopped, r.playbackId, true) != nullptr);
    CHECK_EQ_INT(fs.svc.stats().activeSe, 0);
    RenderLog silent;
    renderCollect(fs.svc, 64, 64, silent);
    CHECK_RANGE(silent.samples, 0, 64, 0.0, 0.0, 0.0);
  }
  {
    FixtureService fs;
    CHECK(fs.ok);
    PlayOptions once;
    once.loop = LoopMode::Once;
    const AudioRequestId req = fs.svc.playSe("se/ExpGauge_Loop", once);
    CHECK(req != 0);
    const AudioCommandResult r = commitAudio(fs.svc, req);
    CHECK(r.ok);
    RenderLog log;
    renderCollect(fs.svc, 384, 64, log);
    CHECK_RANGE(log.samples, 0, 240, kMono8192 * kCenterGain, kMono8192 * kCenterGain, 1e-6);
    CHECK_RANGE(log.samples, 240, 384, 0.0, 0.0, 0.0);
    const AudioServiceEvent* fin =
        findEvent(log.events, CueEventType::SeFinished, r.playbackId, true);
    CHECK(fin != nullptr);
    if (fin != nullptr) CHECK_EQ_INT(fin->frame, 256);
    CHECK_EQ_INT(fs.svc.stats().activeSe, 0);
  }
  {
    FixtureService fs;
    CHECK(fs.ok);
    PlayOptions forceLoop;
    forceLoop.loop = LoopMode::ForceLoop;
    const AudioRequestId req = fs.svc.playSe("se/ClickButton", forceLoop);
    CHECK(req != 0);
    const AudioCommandResult r = commitAudio(fs.svc, req);
    CHECK(r.ok);
    RenderLog log;
    renderCollect(fs.svc, 1024, 64, log);
    CHECK_RANGE(log.samples, 0, 480, kClickL, kClickR, 1e-6);
    CHECK_RANGE(log.samples, 480, 960, kClickL, kClickR, 1e-6);
    CHECK_RANGE(log.samples, 960, 1024, kClickL, kClickR, 1e-6);
    CHECK_EQ_INT(countEventType(log.events, CueEventType::SeFinished), 0);
    CHECK_EQ_INT(fs.svc.stats().activeSe, 1);
    CHECK(commitAudio(fs.svc, fs.svc.stopAllSe()).ok);
    CHECK_EQ_INT(fs.svc.stats().activeSe, 0);
  }

  // ---- pool stealing (lowest priority, oldest tie) and PoolFull rejection
  {
    FixtureService fs;
    CHECK(fs.ok);
    const AudioRequestId q1 = fs.svc.playSe("SC_ClickButton");            // p3
    const AudioRequestId q2 = fs.svc.playSe("se/ClickButton");            // p3
    const AudioRequestId q3 = fs.svc.playSe("SC_ClickVariants");          // p3 (se/ClickButton)
    const AudioRequestId q4 = fs.svc.playSe("SC_Me");                     // p2
    fs.svc.render(nullptr, 0);
    std::vector<AudioCommandResult> results;
    drainResults(fs.svc, results);
    const AudioCommandResult* r1 = findResultById(results, q1);
    const AudioCommandResult* r2 = findResultById(results, q2);
    const AudioCommandResult* r3 = findResultById(results, q3);
    const AudioCommandResult* r4 = findResultById(results, q4);
    CHECK(r1 != nullptr && r1->ok);
    CHECK(r2 != nullptr && r2->ok);
    CHECK(r3 != nullptr && r3->ok);
    CHECK(r4 != nullptr && r4->ok);
    CHECK_EQ_INT(fs.svc.stats().activeSe, 4);

    // 5th: priority 2 variant steals the oldest priority-2 pool voice (SC_Me)
    PlayOptions v1;
    v1.variantIndex = static_cast<size_t>(1);
    const AudioRequestId q5 = fs.svc.playSe("SC_ClickVariants", v1);
    CHECK(q5 != 0);
    std::vector<AudioServiceEvent> ev5;
    const AudioCommandResult r5 = commitAudio(fs.svc, q5, &ev5);
    CHECK(r5.ok);
    CHECK(std::string(r5.resolvedAssetId) == "se/YourMemoOpen");
    const AudioServiceEvent* stolen =
        findEvent(ev5, CueEventType::SeStolen, r4->playbackId, true);
    CHECK(stolen != nullptr);
    if (stolen != nullptr) {
      CHECK(std::string(stolen->assetId) == "me/Me001");
      CHECK(std::string(stolen->cueName) == "SC_Me");
    }
    CHECK(findEvent(ev5, CueEventType::SeStarted, r5.playbackId, true) != nullptr);
    CHECK_EQ_INT(fs.svc.stats().activeSe, 4);
    CHECK_EQ_INT(fs.svc.controller()->stats().seStolen, 1);

    // Lower-priority incoming voice is rejected with PoolFull, pool unchanged.
    PlayOptions low;
    low.priority = 0;
    const AudioRequestId q6 = fs.svc.playSe("se/ClickButton", low);
    CHECK(q6 != 0);
    std::vector<AudioServiceEvent> ev6;
    const AudioCommandResult r6 = commitAudio(fs.svc, q6, &ev6);
    CHECK(!r6.ok);
    CHECK(r6.status == CueStatus::PoolFull);
    CHECK_EQ_INT(countEventType(ev6, CueEventType::SeStolen), 0);
    CHECK_EQ_INT(fs.svc.stats().activeSe, 4);
    CHECK_EQ_INT(fs.svc.controller()->stats().poolFullRejects, 1);
    CHECK_EQ_INT(fs.svc.controller()->stats().seStolen, 1);
  }

  // ---- failure classification through the provider counters
  {
    FixtureService fs;
    CHECK(fs.ok);
    const AudioRequestId g = fs.svc.playSe("SC_Ghost");
    CHECK(g != 0);
    const AudioCommandResult gr = commitAudio(fs.svc, g);
    CHECK(!gr.ok);
    CHECK(gr.status == CueStatus::AssetUnavailable);
    CHECK(std::string(gr.resolvedAssetId) == "se/GhostAsset");
    CHECK(std::string(gr.resolvedCueName) == "SC_Ghost");

    const AudioRequestId m = fs.svc.playSe("se/MismatchMeta");
    CHECK(m != 0);
    const AudioCommandResult mr = commitAudio(fs.svc, m);
    CHECK(!mr.ok);
    CHECK(mr.status == CueStatus::AssetUnavailable);

    const AudioRequestId u = fs.svc.playSe("se/UnsupportedFormat");
    CHECK(u != 0);
    const AudioCommandResult ur = commitAudio(fs.svc, u);
    CHECK(!ur.ok);
    CHECK(ur.status == CueStatus::AssetUnavailable);

    const AudioRequestId n = fs.svc.playSe("Nope");
    CHECK(n != 0);
    const AudioCommandResult nr = commitAudio(fs.svc, n);
    CHECK(!nr.ok);
    CHECK(nr.status == CueStatus::CueNotFound);
    CHECK(std::string(nr.resolvedAssetId).empty());

    const AudioRequestId cs = fs.svc.playSe("CS_MixedEvent");
    CHECK(cs != 0);
    const AudioCommandResult cr = commitAudio(fs.svc, cs);
    CHECK(!cr.ok);
    CHECK(cr.status == CueStatus::NotPlayable);
    CHECK(std::string(cr.resolvedCueName) == "CS_MixedEvent");

    const AudioServiceStats st = fs.svc.stats();
    CHECK_EQ_INT(st.playRequests, 5);
    CHECK_EQ_INT(st.playOk, 0);
    CHECK_EQ_INT(st.playFailures, 5);
    CHECK_EQ_INT(st.assetUnavailable, 3);
    CHECK_EQ_INT(st.activeSe, 0);
    const AssetRegistryAudioProviderStats pst = fs.svc.providerStats();
    CHECK_EQ_INT(pst.registryMisses, 1);
    CHECK_EQ_INT(pst.metadataMismatches, 1);
    CHECK_EQ_INT(pst.unsupportedFormats, 1);
    CHECK_EQ_INT(pst.unexplainedMissing, 0);
    CHECK_EQ_INT(fs.svc.controller()->stats().missingAssets, 3);
  }
}

// ---------------------------------------------------------------------------
// Suite 8: Voice lines, automatic/per-cue/voice ducking, manual triggers,
// priorities and attack/release envelopes
// ---------------------------------------------------------------------------

void suiteVoiceAndDucking() {
  // ---- BGM + voice automatic ducking (voice_active: BGM*0.5, attack/release 0)
  {
    FixtureService fs;
    CHECK(fs.ok);
    PlayOptions bgmOpts;
    bgmOpts.fadeInMs = 0.0f; // asset defaultLoop=true -> Auto loops
    const AudioRequestId bgmReq = fs.svc.playBgm("bgm/LoopBgm", bgmOpts);
    CHECK(bgmReq != 0);
    const AudioCommandResult br = commitAudio(fs.svc, bgmReq);
    CHECK(br.ok);
    CHECK(br.slot == BgmSlot::A);
    RenderLog pre;
    renderCollect(fs.svc, 64, 64, pre);
    CHECK_RANGE(pre.samples, 0, 64, kMono16384, kMono16384, 1e-6);
    CHECK_EQ_INT(fs.svc.controller()->frameClock(), 64);

    std::vector<AudioServiceEvent> voiceEvents;
    const AudioRequestId vReq = fs.svc.playVoice("voice/Line");
    CHECK(vReq != 0);
    const AudioCommandResult vr = commitAudio(fs.svc, vReq, &voiceEvents);
    CHECK(vr.ok);
    CHECK(vr.kind == AudioCommandKind::PlayVoice);
    CHECK(vr.status == CueStatus::Ok);
    CHECK(vr.playbackId != 0);
    CHECK(vr.mixerVoice != kInvalidVoiceHandle);
    CHECK(std::string(vr.resolvedAssetId) == "voice/Line");
    CHECK(std::string(vr.resolvedCueName).empty());
    const AudioServiceEvent* vStarted =
        findEvent(voiceEvents, CueEventType::VoiceStarted, vr.playbackId, true);
    CHECK(vStarted != nullptr);
    if (vStarted != nullptr) CHECK(std::string(vStarted->assetId) == "voice/Line");
    CHECK_EQ_INT(fs.svc.controller()->activeVoiceCount(), 1);
    CHECK(fs.svc.controller()->voicePrimaryActive());
    CHECK(!fs.svc.controller()->voiceQueued());
    CHECK_EQ_INT(fs.svc.stats().activeVoice, 1);
    CHECK_EQ_INT(fs.svc.stats().activeBgm, 1);
    CHECK_EQ_INT(fs.svc.stats().activeMixerVoices, 2);

    RenderLog log;
    appendRender(fs.svc, 2496, 64, log); // absolute frames [64, 2560)
    const double duckedMix = kMono16384 * 0.5 + kMono16384 * kCenterGain;
    CHECK_RANGE(log.samples, 0, 2400, duckedMix, duckedMix, 1e-6);
    CHECK_RANGE(log.samples, 2400, 2432, kMono16384 * 0.5, kMono16384 * 0.5, 1e-6);
    CHECK_RANGE(log.samples, 2432, 2496, kMono16384, kMono16384, 1e-6);
    const AudioServiceEvent* vFin =
        findEvent(log.events, CueEventType::VoiceFinished, vr.playbackId, true);
    CHECK(vFin != nullptr);
    if (vFin != nullptr) {
      CHECK_EQ_INT(vFin->frame, 2496);
      CHECK(std::string(vFin->assetId) == "voice/Line");
    }
    CHECK_EQ_INT(countEventType(log.events, CueEventType::VoiceFinished), 1);
    const AudioServiceStats st = fs.svc.stats();
    CHECK_EQ_INT(st.activeVoice, 0);
    CHECK_EQ_INT(st.activeBgm, 1);
    CHECK_EQ_INT(st.activeMixerVoices, 1);
    CHECK_NEAR(st.bgmDuckFactor, 1.0f, 1e-6);
    CHECK_NEAR(st.bgmGain, 1.0f, 1e-6);
    CHECK_NEAR(fs.svc.controller()->duckFactor(BusId::BGM), 1.0f, 1e-6);

    // BGM remains audible un-ducked afterwards
    RenderLog after;
    appendRender(fs.svc, 64, 64, after);
    CHECK_RANGE(after.samples, 0, 64, kMono16384, kMono16384, 1e-6);
  }

  // ---- per-voice duckGain override (0.25) and release on stopAllVoices
  {
    FixtureService fs;
    CHECK(fs.ok);
    PlayOptions bgmOpts;
    bgmOpts.fadeInMs = 0.0f;
    const AudioRequestId bgmReq = fs.svc.playBgm("bgm/LoopBgm", bgmOpts);
    CHECK(bgmReq != 0);
    CHECK(commitAudio(fs.svc, bgmReq).ok);
    RenderLog pre;
    renderCollect(fs.svc, 64, 64, pre);
    CHECK_RANGE(pre.samples, 0, 64, kMono16384, kMono16384, 1e-6);

    PlayOptions voiceOpts;
    voiceOpts.duckGain = 0.25f;
    const AudioRequestId vReq = fs.svc.playVoice("voice/Line", voiceOpts);
    CHECK(vReq != 0);
    const AudioCommandResult vr = commitAudio(fs.svc, vReq);
    CHECK(vr.ok);

    RenderLog ducked;
    renderCollect(fs.svc, 64, 64, ducked);
    const double expected = kMono16384 * 0.25 + kMono16384 * kCenterGain;
    CHECK_RANGE(ducked.samples, 0, 64, expected, expected, 1e-6);
    CHECK_NEAR(fs.svc.stats().bgmDuckFactor, 0.25f, 1e-6);
    CHECK_NEAR(fs.svc.stats().bgmGain, 0.25f, 1e-6);
    CHECK_NEAR(fs.svc.stats().voiceGain, 1.0f, 1e-6);

    std::vector<AudioServiceEvent> stopEvents;
    const AudioRequestId stopAll = fs.svc.stopAllVoices();
    CHECK(stopAll != 0);
    const AudioCommandResult sr = commitAudio(fs.svc, stopAll, &stopEvents);
    CHECK(sr.ok);
    CHECK(sr.kind == AudioCommandKind::StopAllVoices);
    CHECK(findEvent(stopEvents, CueEventType::VoiceStopped, vr.playbackId, true) != nullptr);
    CHECK_EQ_INT(fs.svc.stats().activeVoice, 0);

    RenderLog released;
    renderCollect(fs.svc, 64, 64, released);
    CHECK_RANGE(released.samples, 0, 64, kMono16384, kMono16384, 1e-6);
    CHECK_NEAR(fs.svc.stats().bgmDuckFactor, 1.0f, 1e-6);
    CHECK_NEAR(fs.svc.stats().bgmGain, 1.0f, 1e-6);
  }

  // ---- queued voice (2 slots), VoiceBusy rejection, promotion on stop
  {
    FixtureService fs;
    CHECK(fs.ok);
    std::vector<AudioServiceEvent> e1;
    const AudioRequestId req1 = fs.svc.playVoice("voice/Line");
    CHECK(req1 != 0);
    const AudioCommandResult r1 = commitAudio(fs.svc, req1, &e1);
    CHECK(r1.ok);
    CHECK(r1.mixerVoice != kInvalidVoiceHandle);
    CHECK(findEvent(e1, CueEventType::VoiceStarted, r1.playbackId, true) != nullptr);

    std::vector<AudioServiceEvent> e2;
    const AudioRequestId req2 = fs.svc.playVoice("voice/Line2");
    CHECK(req2 != 0);
    const AudioCommandResult r2 = commitAudio(fs.svc, req2, &e2);
    CHECK(r2.ok);
    CHECK(r2.playbackId != 0);
    CHECK(r2.playbackId != r1.playbackId);
    CHECK(r2.mixerVoice == kInvalidVoiceHandle);
    CHECK(std::string(r2.resolvedAssetId) == "voice/Line2");
    const AudioServiceEvent* queued =
        findEvent(e2, CueEventType::VoiceQueued, r2.playbackId, true);
    CHECK(queued != nullptr);
    if (queued != nullptr) CHECK(std::string(queued->assetId) == "voice/Line2");
    CHECK_EQ_INT(countEventType(e2, CueEventType::VoiceStarted), 0);
    CHECK(fs.svc.controller()->voiceQueued());
    CHECK_EQ_INT(fs.svc.controller()->activeVoiceCount(), 2);
    CHECK_EQ_INT(fs.svc.stats().activeVoice, 2);

    std::vector<AudioServiceEvent> e3;
    const AudioRequestId req3 = fs.svc.playVoice("voice/Line");
    CHECK(req3 != 0);
    const AudioCommandResult r3 = commitAudio(fs.svc, req3, &e3);
    CHECK(!r3.ok);
    CHECK(r3.status == CueStatus::VoiceBusy);
    CHECK(r3.playbackId == 0);
    const AudioServiceEvent* rejected =
        findEvent(e3, CueEventType::VoiceRejected);
    CHECK(rejected != nullptr);
    if (rejected != nullptr) {
      CHECK(rejected->playbackId == 0);
      CHECK(std::string(rejected->assetId) == "voice/Line");
    }
    CHECK_EQ_INT(fs.svc.controller()->stats().voiceRejected, 1);
    CHECK_EQ_INT(fs.svc.controller()->activeVoiceCount(), 2);

    // stopVoice(primary, 0) promotes the queued line.
    std::vector<AudioServiceEvent> eStop;
    const AudioRequestId stopReq = fs.svc.stopVoice(r1.playbackId, 0.0f);
    CHECK(stopReq != 0);
    const AudioCommandResult sres = commitAudio(fs.svc, stopReq, &eStop);
    CHECK(sres.ok);
    CHECK(findEvent(eStop, CueEventType::VoiceStopped, r1.playbackId, true) != nullptr);
    const AudioServiceEvent* promoted =
        findEvent(eStop, CueEventType::VoiceStarted, r2.playbackId, true);
    CHECK(promoted != nullptr);
    if (promoted != nullptr) CHECK(std::string(promoted->assetId) == "voice/Line2");
    CHECK(!fs.svc.controller()->voiceQueued());
    CHECK(fs.svc.controller()->voicePrimaryActive());
    CHECK_EQ_INT(fs.svc.controller()->activeVoiceCount(), 1);
    CHECK_EQ_INT(fs.svc.stats().activeVoice, 1);
    CHECK_EQ_INT(fs.svc.stats().activeMixerVoices, 1);

    RenderLog log;
    renderCollect(fs.svc, 64, 64, log);
    CHECK_RANGE(log.samples, 0, 64, kMono16384 * kCenterGain, kMono16384 * kCenterGain, 1e-6);

    std::vector<AudioServiceEvent> eStopAll;
    const AudioRequestId stopAll = fs.svc.stopAllVoices();
    CHECK(stopAll != 0);
    const AudioCommandResult sresAll = commitAudio(fs.svc, stopAll, &eStopAll);
    CHECK(sresAll.ok);
    CHECK(findEvent(eStopAll, CueEventType::VoiceStopped, r2.playbackId, true) != nullptr);
    CHECK_EQ_INT(fs.svc.stats().activeVoice, 0);
    CHECK_EQ_INT(fs.svc.stats().activeMixerVoices, 0);
  }

  // ---- manual duck triggers, automatic protection, priority/strongest, clear
  {
    FixtureService fs;
    CHECK(fs.ok);
    AudioRequestId req = fs.svc.setDuckTrigger("manual", BusId::SFX, 0.5f, 10, 0.0f, 0.0f);
    CHECK(req != 0);
    const AudioCommandResult r = commitAudio(fs.svc, req);
    CHECK(r.ok);
    CHECK(r.kind == AudioCommandKind::SetDuckTrigger);
    CHECK(fs.svc.controller()->hasDuckTrigger("manual"));
    CHECK(!fs.svc.controller()->isDuckTriggerActive("manual"));
    CHECK_NEAR(fs.svc.controller()->duckFactor(BusId::SFX), 1.0f, 1e-6);
    CHECK_EQ_INT(fs.svc.controller()->duckTriggerCount(), 2); // manual + automatic

    req = fs.svc.setDuckTriggerActive("manual", true);
    CHECK(req != 0);
    CHECK(commitAudio(fs.svc, req).ok);
    CHECK(fs.svc.controller()->isDuckTriggerActive("manual"));
    RenderLog tick;
    renderCollect(fs.svc, 64, 64, tick);
    CHECK_NEAR(fs.svc.controller()->duckFactor(BusId::SFX), 0.5f, 1e-6);
    CHECK_NEAR(fs.svc.stats().sfxGain, 0.5f, 1e-6);

    // SE click is attenuated by the SFX duck trigger
    const AudioRequestId clickReq = fs.svc.playSe("SC_ClickButton");
    CHECK(clickReq != 0);
    CHECK(commitAudio(fs.svc, clickReq).ok);
    RenderLog clickLog;
    renderCollect(fs.svc, 64, 64, clickLog);
    CHECK_RANGE(clickLog.samples, 0, 64, kClickL * 0.5, kClickR * 0.5, 1e-6);
    CHECK_NEAR(fs.svc.stats().sfxGain, 0.5f, 1e-6);

    // Deactivate -> recovers to 1.0 and next click is full scale
    req = fs.svc.setDuckTriggerActive("manual", false);
    CHECK(req != 0);
    CHECK(commitAudio(fs.svc, req).ok);
    renderCollect(fs.svc, 64, 64, tick);
    CHECK_NEAR(fs.svc.controller()->duckFactor(BusId::SFX), 1.0f, 1e-6);
    CHECK_NEAR(fs.svc.stats().sfxGain, 1.0f, 1e-6);

    CHECK(commitAudio(fs.svc, fs.svc.stopAllSe()).ok);
    const AudioRequestId click2 = fs.svc.playSe("SC_ClickButton");
    CHECK(click2 != 0);
    CHECK(commitAudio(fs.svc, click2).ok);
    RenderLog clickLog2;
    renderCollect(fs.svc, 64, 64, clickLog2);
    CHECK_RANGE(clickLog2.samples, 0, 64, kClickL, kClickR, 1e-6);
    CHECK(commitAudio(fs.svc, fs.svc.stopAllSe()).ok);

    // Automatic voice_active trigger cannot be toggled or converted to manual
    req = fs.svc.setDuckTriggerActive("voice_active", false);
    CHECK(req != 0);
    const AudioCommandResult ar = commitAudio(fs.svc, req);
    CHECK(!ar.ok);
    CHECK(ar.status == CueStatus::InvalidArgument);
    req = fs.svc.setDuckTriggerActive("no_such_trigger", false);
    CHECK(req != 0);
    CHECK(!commitAudio(fs.svc, req).ok);

    req = fs.svc.setDuckTrigger("voice_active", BusId::BGM, 0.7f, 30, 0.0f, 0.0f);
    CHECK(req != 0);
    CHECK(commitAudio(fs.svc, req).ok);
    CHECK(fs.svc.controller()->hasDuckTrigger("voice_active"));
    req = fs.svc.setDuckTriggerActive("voice_active", false);
    CHECK(req != 0);
    CHECK(!commitAudio(fs.svc, req).ok); // still automatic

    // Clearing triggers
    req = fs.svc.clearDuckTrigger("manual");
    CHECK(req != 0);
    const AudioCommandResult cr = commitAudio(fs.svc, req);
    CHECK(cr.ok);
    CHECK(cr.kind == AudioCommandKind::ClearDuckTrigger);
    CHECK(!fs.svc.controller()->hasDuckTrigger("manual"));
    req = fs.svc.clearDuckTrigger("manual");
    CHECK(req != 0);
    CHECK(!commitAudio(fs.svc, req).ok);
    req = fs.svc.clearDuckTrigger("voice_active");
    CHECK(req != 0);
    CHECK(commitAudio(fs.svc, req).ok);
    CHECK_EQ_INT(fs.svc.controller()->duckTriggerCount(), 0);

    // With the automatic trigger cleared, a playing voice no longer ducks BGM.
    PlayOptions bgmOpts;
    bgmOpts.fadeInMs = 0.0f;
    const AudioRequestId bgmReq = fs.svc.playBgm("bgm/LoopBgm", bgmOpts);
    CHECK(bgmReq != 0);
    CHECK(commitAudio(fs.svc, bgmReq).ok);
    RenderLog pre;
    renderCollect(fs.svc, 64, 64, pre);
    CHECK_RANGE(pre.samples, 0, 64, kMono16384, kMono16384, 1e-6);
    const AudioRequestId vReq = fs.svc.playVoice("voice/Line");
    CHECK(vReq != 0);
    CHECK(commitAudio(fs.svc, vReq).ok);
    RenderLog unducked;
    renderCollect(fs.svc, 64, 64, unducked);
    const double sum = kMono16384 + kMono16384 * kCenterGain;
    CHECK_RANGE(unducked.samples, 0, 64, sum, sum, 1e-6);
    CHECK_NEAR(fs.svc.stats().bgmDuckFactor, 1.0f, 1e-6);
    CHECK(commitAudio(fs.svc, fs.svc.stopAllVoices()).ok);
    CHECK(commitAudio(fs.svc, fs.svc.stopAllBgm(0.0f)).ok);
    renderCollect(fs.svc, 64, 64, tick);

    // Strongest attenuation wins across triggers on the same bus.
    CHECK(commitAudio(fs.svc, fs.svc.setDuckTrigger("weak", BusId::SFX, 0.6f, 5, 0.0f, 0.0f)).ok);
    CHECK(commitAudio(fs.svc, fs.svc.setDuckTrigger("strong", BusId::SFX, 0.4f, 1, 0.0f, 0.0f)).ok);
    CHECK(commitAudio(fs.svc, fs.svc.setDuckTriggerActive("weak", true)).ok);
    CHECK(commitAudio(fs.svc, fs.svc.setDuckTriggerActive("strong", true)).ok);
    renderCollect(fs.svc, 64, 64, tick);
    CHECK_NEAR(fs.svc.stats().sfxGain, 0.4f, 1e-6);
    CHECK(commitAudio(fs.svc, fs.svc.setDuckTriggerActive("strong", false)).ok);
    renderCollect(fs.svc, 64, 64, tick);
    CHECK_NEAR(fs.svc.stats().sfxGain, 0.6f, 1e-6);

    req = fs.svc.clearAllDuckTriggers();
    CHECK(req != 0);
    const AudioCommandResult car = commitAudio(fs.svc, req);
    CHECK(car.ok);
    CHECK(car.kind == AudioCommandKind::ClearAllDuckTriggers);
    CHECK_EQ_INT(fs.svc.controller()->duckTriggerCount(), 0);
    renderCollect(fs.svc, 64, 64, tick);
    CHECK_NEAR(fs.svc.stats().sfxGain, 1.0f, 1e-6);
  }

  // ---- attack (125 ms = 6000 f) and release (250 ms = 12000 f) envelopes
  {
    FixtureService fs;
    CHECK(fs.ok);
    PlayOptions bgmOpts;
    bgmOpts.fadeInMs = 0.0f;
    const AudioRequestId bgmReq = fs.svc.playBgm("bgm/LoopBgm", bgmOpts);
    CHECK(bgmReq != 0);
    CHECK(commitAudio(fs.svc, bgmReq).ok);
    RenderLog pre;
    renderCollect(fs.svc, 64, 64, pre);
    CHECK_RANGE(pre.samples, 0, 64, kMono16384, kMono16384, 1e-6);

    AudioRequestId req = fs.svc.setDuckTrigger("slow", BusId::BGM, 0.5f, 10, 125.0f, 250.0f);
    CHECK(req != 0);
    CHECK(commitAudio(fs.svc, req).ok);
    req = fs.svc.setDuckTriggerActive("slow", true);
    CHECK(req != 0);
    CHECK(commitAudio(fs.svc, req).ok);

    RenderLog attack;
    renderCollect(fs.svc, 64, 64, attack);
    const double firstAttack = 1.0 - 0.5 * (64.0 / 6000.0);
    CHECK_RANGE(attack.samples, 0, 64, kMono16384 * firstAttack,
                kMono16384 * firstAttack, 1e-5);
    CHECK_NEAR(fs.svc.controller()->duckFactor(BusId::BGM), firstAttack, 1e-6);
    CHECK_NEAR(fs.svc.stats().bgmGain, firstAttack, 1e-5);

    RenderLog rest;
    appendRender(fs.svc, 6016, 64, rest); // total 6080 frames from activation
    CHECK_RANGE(rest.samples, 6016 - 128, 6016, kMono16384 * 0.5,
                kMono16384 * 0.5, 1e-6);
    CHECK_NEAR(fs.svc.controller()->duckFactor(BusId::BGM), 0.5, 1e-6);
    CHECK_NEAR(fs.svc.stats().bgmDuckFactor, 0.5f, 1e-6);
    CHECK_NEAR(fs.svc.stats().bgmGain, 0.5f, 1e-6);

    req = fs.svc.setDuckTriggerActive("slow", false);
    CHECK(req != 0);
    CHECK(commitAudio(fs.svc, req).ok);
    RenderLog release;
    renderCollect(fs.svc, 64, 64, release);
    const double firstRelease = 0.5 + 0.5 * (64.0 / 12000.0);
    CHECK_RANGE(release.samples, 0, 64, kMono16384 * firstRelease,
                kMono16384 * firstRelease, 1e-5);
    CHECK_NEAR(fs.svc.controller()->duckFactor(BusId::BGM), firstRelease, 1e-6);
    CHECK_NEAR(fs.svc.stats().bgmDuckFactor, firstRelease, 1e-5);

    RenderLog restRelease;
    appendRender(fs.svc, 12032, 64, restRelease); // total 12096 frames from release start
    CHECK_RANGE(restRelease.samples, 12032 - 128, 12032, kMono16384, kMono16384,
                1e-6);
    CHECK_NEAR(fs.svc.controller()->duckFactor(BusId::BGM), 1.0, 1e-6);
    CHECK_NEAR(fs.svc.stats().bgmDuckFactor, 1.0f, 1e-6);
    CHECK_NEAR(fs.svc.stats().bgmGain, 1.0f, 1e-6);
  }
}

// ---------------------------------------------------------------------------
// Suite 9: master volume, bus gains/mutes, SoundClass routing
// ---------------------------------------------------------------------------

void suiteMixerControls() {
  // ---- master volume: immediate desired, clamp [0,4], NaN/inf rejected
  {
    FixtureService fs;
    CHECK(fs.ok);
    PlayOptions bgmOpts;
    bgmOpts.fadeInMs = 0.0f;
    const AudioRequestId bgmReq = fs.svc.playBgm("bgm/LoopBgm", bgmOpts);
    CHECK(bgmReq != 0);
    CHECK(commitAudio(fs.svc, bgmReq).ok);
    RenderLog log;
    renderCollect(fs.svc, 64, 64, log);
    CHECK_RANGE(log.samples, 0, 64, kMono16384, kMono16384, 1e-6);
    CHECK_NEAR(fs.svc.masterVolume(), 1.0f, 0.0);

    AudioRequestId req = fs.svc.setMasterVolume(0.5f);
    CHECK(req != 0);
    CHECK_NEAR(fs.svc.masterVolume(), 0.5f, 0.0); // desired updated immediately
    const AudioCommandResult r = commitAudio(fs.svc, req);
    CHECK(r.ok);
    CHECK(r.kind == AudioCommandKind::SetMasterVolume);
    renderCollect(fs.svc, 64, 64, log);
    CHECK_RANGE(log.samples, 0, 64, kMono16384 * 0.5, kMono16384 * 0.5, 1e-6);
    CHECK_NEAR(fs.svc.stats().masterVolume, 0.5f, 0.0);
    CHECK_NEAR(fs.svc.stats().bgmGain, 1.0f, 0.0);

    // master 0 outputs exact zeros while framesRendered/renderCalls advance
    req = fs.svc.setMasterVolume(0.0f);
    CHECK(req != 0);
    CHECK(commitAudio(fs.svc, req).ok);
    const uint64_t framesBefore = fs.svc.stats().framesRendered;
    const uint64_t callsBefore = fs.svc.stats().renderCalls;
    renderCollect(fs.svc, 64, 64, log);
    CHECK_RANGE(log.samples, 0, 64, 0.0, 0.0, 0.0);
    CHECK_EQ_INT(fs.svc.stats().framesRendered, framesBefore + 64);
    CHECK_EQ_INT(fs.svc.stats().renderCalls, callsBefore + 1);
    CHECK_NEAR(fs.svc.stats().masterVolume, 0.0f, 0.0);

    // NaN / inf are rejected at the API boundary, leaving desired volume intact
    const uint64_t rejectedBefore = fs.svc.stats().commandsRejected;
    CHECK(fs.svc.setMasterVolume(std::numeric_limits<float>::quiet_NaN()) == 0);
    CHECK(fs.svc.setMasterVolume(std::numeric_limits<float>::infinity()) == 0);
    CHECK(fs.svc.setMasterVolume(-std::numeric_limits<float>::infinity()) == 0);
    CHECK_EQ_INT(fs.svc.stats().commandsRejected, rejectedBefore + 3);
    CHECK_NEAR(fs.svc.masterVolume(), 0.0f, 0.0);

    // clamp above 4 and below 0
    req = fs.svc.setMasterVolume(10.0f);
    CHECK(req != 0);
    CHECK(commitAudio(fs.svc, req).ok);
    CHECK_NEAR(fs.svc.masterVolume(), kMasterMax, 0.0);
    CHECK_NEAR(fs.svc.stats().masterVolume, kMasterMax, 0.0);
    renderCollect(fs.svc, 64, 64, log);
    // 0.5 * 4 = 2 -> clamped to 1.0 at the output stage
    CHECK_RANGE(log.samples, 0, 64, 1.0, 1.0, 0.0);

    req = fs.svc.setMasterVolume(-3.0f);
    CHECK(req != 0);
    CHECK(commitAudio(fs.svc, req).ok);
    CHECK_NEAR(fs.svc.masterVolume(), 0.0f, 0.0);
    renderCollect(fs.svc, 64, 64, log);
    CHECK_RANGE(log.samples, 0, 64, 0.0, 0.0, 0.0);

    req = fs.svc.setMasterVolume(1.0f);
    CHECK(req != 0);
    CHECK(commitAudio(fs.svc, req).ok);
    renderCollect(fs.svc, 64, 64, log);
    CHECK_RANGE(log.samples, 0, 64, kMono16384, kMono16384, 1e-6);
  }

  // ---- bus gain clamping, mute preserving gain, invalid bus / NaN rejection
  {
    FixtureService fs;
    CHECK(fs.ok);
    PlayOptions bgmOpts;
    bgmOpts.fadeInMs = 0.0f;
    const AudioRequestId bgmReq = fs.svc.playBgm("bgm/LoopBgm", bgmOpts);
    CHECK(bgmReq != 0);
    CHECK(commitAudio(fs.svc, bgmReq).ok);
    RenderLog log;
    renderCollect(fs.svc, 64, 64, log);

    AudioRequestId req = fs.svc.setBusGain(BusId::BGM, 0.5f);
    CHECK(req != 0);
    const AudioCommandResult r = commitAudio(fs.svc, req);
    CHECK(r.ok);
    CHECK(r.kind == AudioCommandKind::SetBusGain);
    CHECK_NEAR(fs.svc.stats().bgmGain, 0.5f, 0.0);
    renderCollect(fs.svc, 64, 64, log);
    CHECK_RANGE(log.samples, 0, 64, kMono16384 * 0.5, kMono16384 * 0.5, 1e-6);

    req = fs.svc.setBusGain(BusId::BGM, 9.0f); // clamped to 4.0
    CHECK(req != 0);
    CHECK(commitAudio(fs.svc, req).ok);
    CHECK_NEAR(fs.svc.stats().bgmGain, kMasterMax, 0.0);
    renderCollect(fs.svc, 64, 64, log);
    CHECK_RANGE(log.samples, 0, 64, 1.0, 1.0, 0.0); // mixer clamps to [-1,1]

    req = fs.svc.setBusGain(BusId::BGM, -1.0f); // clamped to 0.0
    CHECK(req != 0);
    CHECK(commitAudio(fs.svc, req).ok);
    CHECK_NEAR(fs.svc.stats().bgmGain, 0.0f, 0.0);
    renderCollect(fs.svc, 64, 64, log);
    CHECK_RANGE(log.samples, 0, 64, 0.0, 0.0, 0.0);

    req = fs.svc.setBusGain(BusId::BGM, 1.0f);
    CHECK(req != 0);
    CHECK(commitAudio(fs.svc, req).ok);
    renderCollect(fs.svc, 64, 64, log);
    CHECK_RANGE(log.samples, 0, 64, kMono16384, kMono16384, 1e-6);

    // Mute silences the bus while the published gain remains unchanged.
    req = fs.svc.setBusMuted(BusId::BGM, true);
    CHECK(req != 0);
    CHECK(commitAudio(fs.svc, req).ok);
    CHECK(fs.svc.controller()->busMuted(BusId::BGM));
    CHECK_NEAR(fs.svc.stats().bgmGain, 1.0f, 0.0);
    renderCollect(fs.svc, 64, 64, log);
    CHECK_RANGE(log.samples, 0, 64, 0.0, 0.0, 0.0);
    CHECK_NEAR(fs.svc.stats().bgmGain, 1.0f, 0.0);

    req = fs.svc.setBusMuted(BusId::BGM, false);
    CHECK(req != 0);
    CHECK(commitAudio(fs.svc, req).ok);
    CHECK(!fs.svc.controller()->busMuted(BusId::BGM));
    renderCollect(fs.svc, 64, 64, log);
    CHECK_RANGE(log.samples, 0, 64, kMono16384, kMono16384, 1e-6);

    const uint64_t rejectedBefore = fs.svc.stats().commandsRejected;
    CHECK(fs.svc.setBusGain(static_cast<BusId>(99), 0.5f) == 0);
    CHECK(fs.svc.setBusGain(BusId::SFX, std::numeric_limits<float>::quiet_NaN()) == 0);
    CHECK(fs.svc.setBusGain(BusId::SFX, std::numeric_limits<float>::infinity()) == 0);
    CHECK(fs.svc.setBusMuted(static_cast<BusId>(99), true) == 0);
    CHECK_EQ_INT(fs.svc.stats().commandsRejected, rejectedBefore + 4);
  }

  // ---- SoundClass routing to buses + SFX bus gain/mute render checks
  {
    FixtureService fs;
    CHECK(fs.ok);
    AudioRequestId req = fs.svc.setSoundClassGain("SC_SE", 0.25f);
    CHECK(req != 0);
    const AudioCommandResult r = commitAudio(fs.svc, req);
    CHECK(r.ok);
    CHECK(r.kind == AudioCommandKind::SetSoundClassGain);
    CHECK_NEAR(fs.svc.stats().sfxGain, 0.25f, 0.0);

    const AudioRequestId clickReq = fs.svc.playSe("SC_ClickButton");
    CHECK(clickReq != 0);
    CHECK(commitAudio(fs.svc, clickReq).ok);
    RenderLog log;
    renderCollect(fs.svc, 64, 64, log);
    CHECK_RANGE(log.samples, 0, 64, kClickL * 0.25, kClickR * 0.25, 1e-6);
    CHECK(commitAudio(fs.svc, fs.svc.stopAllSe()).ok);

    req = fs.svc.setSoundClassMuted("SC_SE", true);
    CHECK(req != 0);
    const AudioCommandResult mr = commitAudio(fs.svc, req);
    CHECK(mr.ok);
    CHECK(mr.kind == AudioCommandKind::SetSoundClassMuted);
    CHECK(fs.svc.controller()->busMuted(BusId::SFX));
    CHECK_NEAR(fs.svc.stats().sfxGain, 0.25f, 0.0);
    const AudioRequestId clickMuted = fs.svc.playSe("SC_ClickButton");
    CHECK(clickMuted != 0);
    CHECK(commitAudio(fs.svc, clickMuted).ok);
    renderCollect(fs.svc, 64, 64, log);
    CHECK_RANGE(log.samples, 0, 64, 0.0, 0.0, 0.0);
    CHECK(commitAudio(fs.svc, fs.svc.stopAllSe()).ok);

    req = fs.svc.setSoundClassMuted("SC_SE", false);
    CHECK(req != 0);
    CHECK(commitAudio(fs.svc, req).ok);
    CHECK(!fs.svc.controller()->busMuted(BusId::SFX));
    const AudioRequestId clickBack = fs.svc.playSe("SC_ClickButton");
    CHECK(clickBack != 0);
    CHECK(commitAudio(fs.svc, clickBack).ok);
    renderCollect(fs.svc, 64, 64, log);
    CHECK_RANGE(log.samples, 0, 64, kClickL * 0.25, kClickR * 0.25, 1e-6);
    CHECK(commitAudio(fs.svc, fs.svc.stopAllSe()).ok);

    req = fs.svc.setSoundClassGain("SC_SE", 1.0f);
    CHECK(req != 0);
    CHECK(commitAudio(fs.svc, req).ok);
    CHECK_NEAR(fs.svc.stats().sfxGain, 1.0f, 0.0);

    // SC_Master -> Master bus scales every bus (checked with looping BGM)
    PlayOptions bgmOpts;
    bgmOpts.fadeInMs = 0.0f;
    const AudioRequestId bgmReq = fs.svc.playBgm("bgm/LoopBgm", bgmOpts);
    CHECK(bgmReq != 0);
    CHECK(commitAudio(fs.svc, bgmReq).ok);
    req = fs.svc.setSoundClassGain("SC_Master", 0.5f);
    CHECK(req != 0);
    CHECK(commitAudio(fs.svc, req).ok);
    CHECK_NEAR(fs.svc.controller()->busGain(BusId::Master), 0.5f, 0.0);
    CHECK_NEAR(fs.svc.stats().masterBusGain, 0.5f, 0.0);
    renderCollect(fs.svc, 64, 64, log);
    CHECK_RANGE(log.samples, 0, 64, kMono16384 * 0.5, kMono16384 * 0.5, 1e-6);

    req = fs.svc.setSoundClassGain("SC_Master", 1.0f);
    CHECK(req != 0);
    CHECK(commitAudio(fs.svc, req).ok);
    CHECK_NEAR(fs.svc.stats().masterBusGain, 1.0f, 0.0);

    // SC_BGM -> BGM bus
    req = fs.svc.setSoundClassGain("SC_BGM", 0.5f);
    CHECK(req != 0);
    CHECK(commitAudio(fs.svc, req).ok);
    CHECK_NEAR(fs.svc.stats().bgmGain, 0.5f, 0.0);
    renderCollect(fs.svc, 64, 64, log);
    CHECK_RANGE(log.samples, 0, 64, kMono16384 * 0.5, kMono16384 * 0.5, 1e-6);
    CHECK(commitAudio(fs.svc, fs.svc.setSoundClassGain("SC_BGM", 1.0f)).ok);
    CHECK(commitAudio(fs.svc, fs.svc.stopAllBgm(0.0f)).ok);
    renderCollect(fs.svc, 64, 64, log);

    // SC_Voice -> Voice bus (BGM stopped so no ducking component)
    req = fs.svc.setSoundClassGain("SC_Voice", 0.5f);
    CHECK(req != 0);
    CHECK(commitAudio(fs.svc, req).ok);
    CHECK_NEAR(fs.svc.stats().voiceGain, 0.5f, 0.0);
    const AudioRequestId vReq = fs.svc.playVoice("voice/Line");
    CHECK(vReq != 0);
    CHECK(commitAudio(fs.svc, vReq).ok);
    renderCollect(fs.svc, 64, 64, log);
    CHECK_RANGE(log.samples, 0, 64, kMono16384 * kCenterGain * 0.5,
                kMono16384 * kCenterGain * 0.5, 1e-6);
    CHECK(commitAudio(fs.svc, fs.svc.stopAllVoices()).ok);
    CHECK(commitAudio(fs.svc, fs.svc.setSoundClassGain("SC_Voice", 1.0f)).ok);

    // SC_UI -> UI bus (stat published even without a UI-bus voice)
    req = fs.svc.setSoundClassGain("SC_UI", 0.5f);
    CHECK(req != 0);
    CHECK(commitAudio(fs.svc, req).ok);
    CHECK_NEAR(fs.svc.stats().uiGain, 0.5f, 0.0);
    CHECK_NEAR(fs.svc.controller()->busGain(BusId::UI), 0.5f, 0.0);

    // Invalid sound classes / arguments are rejected at the API boundary.
    const uint64_t rejectedBefore = fs.svc.stats().commandsRejected;
    const std::string tooLong(64, 'X');
    CHECK(fs.svc.setSoundClassGain("SC_Nope", 0.5f) == 0);
    CHECK(fs.svc.setSoundClassGain(tooLong, 0.5f) == 0);
    CHECK(fs.svc.setSoundClassGain("", 0.5f) == 0);
    CHECK(fs.svc.setSoundClassGain("SC_SE", std::numeric_limits<float>::quiet_NaN()) == 0);
    CHECK(fs.svc.setSoundClassGain("SC_SE", std::numeric_limits<float>::infinity()) == 0);
    CHECK(fs.svc.setSoundClassMuted("SC_Nope", true) == 0);
    CHECK(fs.svc.setSoundClassMuted("", true) == 0);
    CHECK(fs.svc.setSoundClassMuted(tooLong, true) == 0);
    CHECK_EQ_INT(fs.svc.stats().commandsRejected, rejectedBefore + 8);
  }
}

// ---------------------------------------------------------------------------
// Suite 10: preload helpers, renderInt16 equivalence, renderCallback adapter
// ---------------------------------------------------------------------------

void suitePreloadAndAdapters() {
  // ---- preloadAsset / preloadCue counters and cache behavior
  {
    FixtureService fs;
    CHECK(fs.ok);
    AssetRegistryAudioProviderStats pst = fs.svc.providerStats();
    CHECK_EQ_INT(pst.preloadRequests, 0);
    CHECK_EQ_INT(pst.clipRequests, 0);
    CHECK_EQ_INT(pst.clipsLoaded, 0);
    CHECK_EQ_INT(pst.cacheEntries, 0);
    CHECK_EQ_INT(pst.cacheMisses, 0);
    CHECK_EQ_INT(pst.cacheHits, 0);
    CHECK_EQ_INT(pst.preloadFailures, 0);

    CHECK(fs.svc.preloadAsset("se/ClickButton"));
    pst = fs.svc.providerStats();
    CHECK_EQ_INT(pst.preloadRequests, 1);
    CHECK_EQ_INT(pst.clipRequests, 1);
    CHECK_EQ_INT(pst.clipsLoaded, 1);
    CHECK_EQ_INT(pst.cacheEntries, 1);
    CHECK_EQ_INT(pst.cacheMisses, 1);
    CHECK_EQ_INT(pst.cacheHits, 0);
    CHECK_EQ_INT(pst.preloadFailures, 0);

    CHECK(fs.svc.preloadAsset("se/ClickButton")); // cache hit still reports true
    pst = fs.svc.providerStats();
    CHECK_EQ_INT(pst.preloadRequests, 2);
    CHECK_EQ_INT(pst.clipRequests, 2);
    CHECK_EQ_INT(pst.clipsLoaded, 1);
    CHECK_EQ_INT(pst.cacheEntries, 1);
    CHECK_EQ_INT(pst.cacheHits, 1);

    CHECK(!fs.svc.preloadAsset("se/GhostAsset")); // registry miss
    CHECK(!fs.svc.preloadAsset("nope/Missing"));  // catalog miss
    CHECK(!fs.svc.preloadAsset("se/MismatchMeta"));
    CHECK(!fs.svc.preloadAsset("se/UnsupportedFormat"));
    CHECK(!fs.svc.preloadAsset(""));
    pst = fs.svc.providerStats();
    CHECK_EQ_INT(pst.preloadRequests, 7);
    CHECK_EQ_INT(pst.preloadFailures, 5);
    CHECK_EQ_INT(pst.registryMisses, 1);
    CHECK_EQ_INT(pst.catalogMisses, 2);
    CHECK_EQ_INT(pst.metadataMismatches, 1);
    CHECK_EQ_INT(pst.unsupportedFormats, 1);
    CHECK_EQ_INT(pst.clipsLoaded, 1);
    CHECK_EQ_INT(pst.cacheEntries, 1);

    CHECK_EQ_INT(fs.svc.preloadCue("SC_ClickVariants"), 2); // Click hit + YourMemo miss
    pst = fs.svc.providerStats();
    CHECK_EQ_INT(pst.preloadRequests, 9);
    CHECK_EQ_INT(pst.clipsLoaded, 2);
    CHECK_EQ_INT(pst.cacheEntries, 2);
    CHECK_EQ_INT(pst.cacheMisses, 2);
    CHECK_EQ_INT(pst.cacheHits, 2);

    // BGM assets are streams: preloadCue skips them without touching provider.
    CHECK_EQ_INT(fs.svc.preloadCue("bgm/LoopBgm"), 0);
    CHECK_EQ_INT(fs.svc.preloadCue("SC_LoopBgm"), 0);
    CHECK_EQ_INT(fs.svc.providerStats().preloadRequests, 9);

    CHECK_EQ_INT(fs.svc.preloadCue("SC_Me"), 1);
    CHECK_EQ_INT(fs.svc.preloadCue("ClickButton"), 1); // unique bare name, cache hit
    CHECK_EQ_INT(fs.svc.providerStats().preloadRequests, 11);
    CHECK_EQ_INT(fs.svc.providerStats().clipsLoaded, 3);
    CHECK_EQ_INT(fs.svc.providerStats().cacheEntries, 3);
    CHECK_EQ_INT(fs.svc.providerStats().cacheHits, 3);

    CHECK_EQ_INT(fs.svc.preloadCue("SC_Ghost"), 0); // resolves to se/GhostAsset
    pst = fs.svc.providerStats();
    CHECK_EQ_INT(pst.preloadRequests, 12);
    CHECK_EQ_INT(pst.preloadFailures, 6);
    CHECK_EQ_INT(pst.registryMisses, 2);

    CHECK_EQ_INT(fs.svc.preloadCue("Nope"), 0);
    CHECK_EQ_INT(fs.svc.preloadCue(""), 0);
    CHECK_EQ_INT(fs.svc.providerStats().preloadRequests, 12);

    // CS_* EventScript cues resolve to their effective non-BGM assets:
    // bgm/LoopBgm (skipped), se/ClickButton (hit), se/YourMemoOpen (hit).
    CHECK_EQ_INT(fs.svc.preloadCue("CS_MixedEvent"), 2);
    pst = fs.svc.providerStats();
    CHECK_EQ_INT(pst.preloadRequests, 14);
    CHECK_EQ_INT(pst.clipRequests, 14);
    CHECK_EQ_INT(pst.cacheHits, 5);
    CHECK_EQ_INT(pst.cacheMisses, 3);
    CHECK_EQ_INT(pst.clipsLoaded, 3);
    CHECK_EQ_INT(pst.cacheEntries, 3);
    CHECK_EQ_INT(pst.preloadFailures, 6);
    CHECK_EQ_INT(pst.registryMisses, 2);
    CHECK_EQ_INT(pst.catalogMisses, 2);
    CHECK_EQ_INT(pst.metadataMismatches, 1);
    CHECK_EQ_INT(pst.unsupportedFormats, 1);
    CHECK_EQ_INT(pst.unexplainedMissing, 0);
  }

  // ---- renderInt16 is bit-identical to convertFloatToPcm16(render())
  {
    FixtureService fFloat;
    FixtureService fInt;
    CHECK(fFloat.ok);
    CHECK(fInt.ok);
    const AudioRequestId rqF = fFloat.svc.playSe("SC_ClickButton");
    const AudioRequestId rqI = fInt.svc.playSe("SC_ClickButton");
    CHECK(rqF != 0 && rqI != 0);
    CHECK(commitAudio(fFloat.svc, rqF).ok);
    CHECK(commitAudio(fInt.svc, rqI).ok);

    constexpr size_t kFrames = 576;
    std::vector<float> fbuf(kFrames * 2, 0.0f);
    std::vector<int16_t> ibuf(kFrames * 2, 9999);
    for (size_t off = 0; off < kFrames; off += 64) {
      fFloat.svc.render(fbuf.data() + off * 2, 64);
      fInt.svc.renderInt16(ibuf.data() + off * 2, 64);
    }
    bool bitEqual = true;
    for (size_t i = 0; i < kFrames * 2; ++i) {
      if (ibuf[i] != floatToPcm16(fbuf[i])) {
        bitEqual = false;
        break;
      }
    }
    CHECK(bitEqual);
    CHECK(allInt16Equal(ibuf.data(), 480, 16384, 8192));
    CHECK(allInt16Equal(ibuf.data() + 480 * 2, kFrames - 480, 0, 0));
    const AudioServiceStats sInt = fInt.svc.stats();
    CHECK_EQ_INT(sInt.framesRendered, kFrames);
    CHECK_EQ_INT(sInt.renderCalls, kFrames / 64);
    CHECK_EQ_INT(sInt.masterVolume, 1);
    CHECK_EQ_INT(sInt.renderExceptions, 0);

    // nullptr output is a no-op (frames > 0) and the zero-frame form pumps.
    fInt.svc.renderInt16(nullptr, 64);
    CHECK_EQ_INT(fInt.svc.stats().renderCalls, kFrames / 64);
    CHECK_EQ_INT(fInt.svc.stats().framesRendered, kFrames);

    // render(nullptr, frames>0) is a no-op: it neither pumps nor counts frames.
    FixtureService fNull;
    CHECK(fNull.ok);
    const AudioRequestId rqN = fNull.svc.playSe("SC_ClickButton");
    CHECK(rqN != 0);
    fNull.svc.render(nullptr, 64);
    CHECK_EQ_INT(fNull.svc.stats().framesRendered, 0);
    CHECK_EQ_INT(fNull.svc.stats().renderCalls, 0);
    CHECK_EQ_INT(fNull.svc.stats().commandsApplied, 0);
    fNull.svc.render(nullptr, 0); // pump-only form applies the queued play
    CHECK_EQ_INT(fNull.svc.stats().commandsApplied, 1);
    CHECK_EQ_INT(fNull.svc.stats().activeSe, 1);
    CHECK_EQ_INT(fNull.svc.stats().framesRendered, 0);
    CHECK_EQ_INT(fNull.svc.stats().renderCalls, 0);

    FixtureService fPump;
    CHECK(fPump.ok);
    std::vector<int16_t> sentinel(128, 12345);
    const AudioRequestId rqP = fPump.svc.playSe("SC_ClickButton");
    CHECK(rqP != 0);
    fPump.svc.renderInt16(sentinel.data(), 0);
    AudioCommandResult pr{};
    CHECK(fPump.svc.pollResult(pr));
    CHECK(pr.requestId == rqP);
    CHECK(pr.ok);
    bool sentinelIntact = true;
    for (int16_t v : sentinel) {
      if (v != 12345) sentinelIntact = false;
    }
    CHECK(sentinelIntact);
    CHECK_EQ_INT(fPump.svc.stats().framesRendered, 0);
    CHECK_EQ_INT(fPump.svc.stats().renderCalls, 0);
  }

  // ---- renderCallback adapter: user==AudioService*, null user zero-fills
  {
    FixtureService fA;
    FixtureService fB;
    CHECK(fA.ok && fB.ok);
    CHECK(commitAudio(fA.svc, fA.svc.playSe("SC_ClickButton")).ok);
    CHECK(commitAudio(fB.svc, fB.svc.playSe("SC_ClickButton")).ok);
    std::vector<float> bufA(128, 0.0f);
    std::vector<float> bufB(128, 0.0f);
    AudioService::renderCallback(&fA.svc, bufA.data(), 64);
    fB.svc.render(bufB.data(), 64);
    bool identical = true;
    for (size_t i = 0; i < 128; ++i) {
      if (bufA[i] != bufB[i]) identical = false;
    }
    CHECK(identical);
    for (size_t f = 0; f < 64; ++f) {
      CHECK_NEAR(bufA[f * 2], kClickL, 1e-6);
      CHECK_NEAR(bufA[f * 2 + 1], kClickR, 1e-6);
    }
    CHECK_EQ_INT(fA.svc.stats().framesRendered, 64);
    CHECK_EQ_INT(fA.svc.stats().renderCalls, 1);

    std::vector<float> zeroBuf(128, 0.25f);
    AudioService::renderCallback(nullptr, zeroBuf.data(), 64);
    bool allZero = true;
    for (float v : zeroBuf) {
      if (v != 0.0f) allZero = false;
    }
    CHECK(allZero);
    AudioService::renderCallback(nullptr, nullptr, 64);
    AudioService::renderCallback(&fA.svc, nullptr, 64);
    CHECK_EQ_INT(fA.svc.stats().framesRendered, 64); // nullptr output is a no-op
  }
}

// ---------------------------------------------------------------------------
// Suite 11: Ps4AudioRuntime integration through AudioService::renderCallback
// (dedicated audio thread, blocking fake device, 256-frame blocks)
// ---------------------------------------------------------------------------

void suitePs4RuntimeIntegration() {
  // ---- openWithCallback rejects a null callback and non-48k-stereo specs
  {
    FixtureService fs;
    CHECK(fs.ok);
    Ps4AudioRuntimeConfig rtCfg;
    rtCfg.backend.blockFrames = 256;
    rtCfg.backend.deviceQueueBlocks = 4;
    rtCfg.hostBlockingOutput = true;
    Ps4AudioRuntime bad(rtCfg);
    std::string err = "sentinel";
    CHECK(!bad.openWithCallback(AudioSpec{48000, 2}, nullptr, &fs.svc, &err));
    CHECK(!err.empty());
    CHECK(err.find("non-null callback") != std::string::npos);
    CHECK(!bad.isOpen());
    CHECK(!bad.start());

    err = "sentinel";
    CHECK(!bad.openWithCallback(AudioSpec{44100, 2}, &AudioService::renderCallback,
                                &fs.svc, &err));
    CHECK(err.find("negotiation rejected") != std::string::npos);
    CHECK(!bad.isOpen());

    err = "sentinel";
    CHECK(!bad.openWithCallback(AudioSpec{48000, 1}, &AudioService::renderCallback,
                                &fs.svc, &err));
    CHECK(err.find("negotiation rejected") != std::string::npos);
    CHECK(!bad.isOpen());
  }

  // ---- full path: play request -> audio thread -> fake device -> stop/close
  {
    FixtureService fs;
    CHECK(fs.ok);
    Ps4AudioRuntimeConfig rtCfg;
    rtCfg.backend.blockFrames = 256;
    rtCfg.backend.deviceQueueBlocks = 4;
    rtCfg.hostBlockingOutput = true;

    Ps4AudioRuntime rt(rtCfg);
    std::string err = "sentinel";
    CHECK(rt.openWithCallback(AudioSpec{48000, 2}, &AudioService::renderCallback, &fs.svc,
                              &err));
    CHECK(err.empty());
    CHECK(rt.isOpen());
    CHECK(!rt.isRunning());
    CHECK(rt.deviceSpec().sampleRate == 48000);
    CHECK(rt.deviceSpec().channels == 2);

    // Enqueue on the control thread before the audio thread starts. The first
    // render callback on the audio thread drains AudioService's command ring.
    const AudioRequestId req = fs.svc.playSe("SC_ClickButton");
    CHECK(req != 0);
    CHECK(rt.start());
    CHECK(rt.isRunning());

    FakePs4AudioOutDevice& fake = rt.backend().fakeDevice();
    std::vector<int16_t> stream; // interleaved stereo PCM seen by the device
    const size_t kBlocksToConsume = 3; // 768 frames -> boundary 512 polled
    for (size_t b = 0; b < kBlocksToConsume; ++b) {
      CHECK(fake.waitForQueuedBlocks(1, 3000));
      std::vector<int16_t> block(256 * 2, 0);
      const size_t got = fake.consumeFrames(block.data(), 256);
      CHECK_EQ_INT(got, 256);
      stream.insert(stream.end(), block.begin(), block.end());
    }
    rt.stop();
    CHECK(!rt.isRunning());
    rt.close();
    CHECK(!rt.isOpen());

    // 480-frame click (16384, 8192) rendered in 256-frame blocks, then silence.
    CHECK_EQ_INT(stream.size(), 768 * 2);
    bool blocksOk = true;
    size_t firstBadFrame = 0;
    for (size_t f = 0; f < 768 && blocksOk; ++f) {
      const int16_t expectL = f < 480 ? 16384 : 0;
      const int16_t expectR = f < 480 ? 8192 : 0;
      if (stream[f * 2] != expectL || stream[f * 2 + 1] != expectR) {
        blocksOk = false;
        firstBadFrame = f;
      }
    }
    if (!blocksOk) {
      std::cout << "  runtime stream mismatch at frame " << firstBadFrame << " got ("
                << stream[firstBadFrame * 2] << "," << stream[firstBadFrame * 2 + 1]
                << ")\n";
    }
    CHECK(blocksOk);

    const Ps4AudioTelemetry tel = rt.telemetry();
    CHECK(!tel.open);
    CHECK(!tel.running);
    CHECK(!tel.paused);
    CHECK(tel.callbacks >= kBlocksToConsume);
    CHECK(tel.blocksRendered == tel.callbacks);
    CHECK(tel.framesRendered >= 768);
    CHECK(tel.framesRendered == tel.callbacks * 256);
    CHECK_EQ_INT(tel.deviceErrors, 0);
    CHECK_EQ_INT(tel.overrunEvents, 0);
    CHECK_EQ_INT(tel.underrunEvents, 0);
    CHECK(tel.blocksSubmitted >= kBlocksToConsume);
    CHECK(fake.submittedBlocks() >= kBlocksToConsume);
    CHECK(fake.submittedFrames() >= kBlocksToConsume * 256);
    CHECK_EQ_INT(fake.consumedFrames(), 768);
    CHECK_EQ_INT(fake.underrunEvents(), 0);
    CHECK_EQ_INT(fake.overrunEvents(), 0);

    // Audio-thread work is visible through AudioService stats (atomics).
    AudioServiceStats st = fs.svc.stats();
    CHECK(st.commandsApplied >= 1);
    CHECK_EQ_INT(st.commandsEnqueued, st.commandsApplied);
    CHECK_EQ_INT(st.commandsRejected, 0);
    CHECK_EQ_INT(st.commandsDropped, 0);
    CHECK_EQ_INT(st.renderExceptions, 0);
    CHECK_EQ_INT(st.playRequests, 1);
    CHECK_EQ_INT(st.playOk, 1);
    CHECK_EQ_INT(st.playFailures, 0);
    CHECK_EQ_INT(st.resultsEnqueued, 1);
    CHECK_EQ_INT(st.resultsPending, 1);
    CHECK_EQ_INT(st.framesRendered, tel.framesRendered);
    CHECK_EQ_INT(st.renderCalls, tel.callbacks);
    CHECK_EQ_INT(st.activeSe, 0); // finished at boundary 512
    CHECK_NEAR(st.sfxGain, 1.0f, 0.0);

    // Results and events produced on the audio thread are now drained.
    AudioCommandResult pr{};
    CHECK(fs.svc.pollResult(pr));
    CHECK(pr.requestId == req);
    CHECK(pr.kind == AudioCommandKind::PlaySe);
    CHECK(pr.ok);
    CHECK(pr.status == CueStatus::Ok);
    CHECK(pr.playbackId != 0);
    CHECK(std::string(pr.resolvedAssetId) == "se/ClickButton");
    CHECK(!fs.svc.pollResult(pr)); // exactly one result

    std::vector<AudioServiceEvent> events;
    drainEvents(fs.svc, events);
    CHECK_EQ_INT(countEventType(events, CueEventType::SeStarted), 1);
    CHECK_EQ_INT(countEventType(events, CueEventType::SeFinished), 1);
    CHECK(findEvent(events, CueEventType::SeStarted, 0, false) != nullptr);
    st = fs.svc.stats();
    CHECK_EQ_INT(st.resultsPending, 0);
    CHECK_EQ_INT(st.eventsPending, 0);
    CHECK_EQ_INT(st.eventsEnqueued, 2);
    CHECK_EQ_INT(st.eventsDropped, 0);

    // Polling the service again after the runtime is closed is a safe no-op.
    fs.svc.render(nullptr, 0);
    CHECK_EQ_INT(fs.svc.stats().framesRendered, st.framesRendered);
    CHECK_EQ_INT(fs.svc.stats().renderCalls, st.renderCalls);
  }
}

// ---------------------------------------------------------------------------
// Suite 12: threaded SPSC smoke test - control thread submits 3000 commands
// while the audio thread renders and the control thread polls results.
// ---------------------------------------------------------------------------

void suiteThreadedSpscSmoke() {
  FixtureService fs;
  CHECK(fs.ok);

  std::atomic<bool> stop{false};
  std::atomic<uint64_t> blocksRendered{0};
  std::thread audioThread([&]() {
    std::vector<float> block(64 * 2, 0.0f);
    std::vector<AudioServiceEvent> events;
    while (!stop.load(std::memory_order_acquire)) {
      fs.svc.render(block.data(), 64);
      blocksRendered.fetch_add(1, std::memory_order_relaxed);
      events.clear();
      drainEvents(fs.svc, events);
      std::this_thread::yield();
    }
  });

  constexpr int kCommands = 3000;
  uint64_t accepted = 0;
  uint64_t droppedAtBoundary = 0;
  uint64_t polledResults = 0;
  bool resultShapeOk = true;
  float lastAcceptedGain = 1.0f;
  std::set<uint64_t> seenRequestIds;

  const auto pollAvailable = [&]() {
    AudioCommandResult r{};
    while (fs.svc.pollResult(r)) {
      ++polledResults;
      if (!r.ok || r.kind != AudioCommandKind::SetBusGain || r.requestId == 0 ||
          !seenRequestIds.insert(r.requestId).second) {
        resultShapeOk = false;
      }
    }
  };

  for (int i = 0; i < kCommands; ++i) {
    const float gain = (i % 2 == 0) ? 0.5f : 1.0f;
    const AudioRequestId id = fs.svc.setBusGain(BusId::SFX, gain);
    if (id != 0) {
      ++accepted;
      lastAcceptedGain = gain;
    } else {
      ++droppedAtBoundary;
    }
    pollAvailable();
    if ((i & 31) == 0) std::this_thread::yield();
  }

  // Wait until the audio thread has drained every accepted command.
  const auto deadline = std::chrono::steady_clock::now() + std::chrono::seconds(10);
  while (std::chrono::steady_clock::now() < deadline) {
    if (fs.svc.stats().commandsApplied >= accepted) break;
    std::this_thread::sleep_for(std::chrono::milliseconds(1));
  }
  stop.store(true, std::memory_order_release);
  audioThread.join();

  // Quiescent now: publish final state and collect any leftover results.
  fs.svc.render(nullptr, 0);
  pollAvailable();

  const AudioServiceStats st = fs.svc.stats();
  const uint64_t blocks = blocksRendered.load(std::memory_order_relaxed);
  CHECK(accepted >= 256); // first 256 pushes must fit even without draining
  CHECK_EQ_INT(accepted + droppedAtBoundary, kCommands);
  CHECK_EQ_INT(st.commandsRejected, 0);
  CHECK_EQ_INT(st.commandsEnqueued, accepted);
  CHECK_EQ_INT(st.commandsDropped, droppedAtBoundary);
  CHECK_EQ_INT(st.commandsApplied, accepted);
  CHECK_EQ_INT(st.resultsEnqueued + st.resultsDropped, accepted);
  CHECK_EQ_INT(polledResults, st.resultsEnqueued);
  CHECK_EQ_INT(st.resultsPending, 0);
  CHECK_EQ_INT(st.eventsEnqueued, 0);
  CHECK_EQ_INT(st.renderExceptions, 0);
  CHECK(resultShapeOk);
  CHECK_EQ_INT(seenRequestIds.size(), polledResults);
  CHECK(blocks >= 1);
  CHECK_EQ_INT(st.renderCalls, blocks);
  CHECK_EQ_INT(st.framesRendered, blocks * 64);
  CHECK_NEAR(st.sfxGain, lastAcceptedGain, 0.0);
  CHECK_NEAR(fs.svc.controller()->busGain(BusId::SFX), lastAcceptedGain, 0.0);
}

// === PART2-END ===

} // namespace

int main(int argc, char** argv) {
  for (int i = 1; i < argc; ++i) {
    const std::string arg = argv[i];
    if (arg == "--fixture-dir" && i + 1 < argc) {
      gFixtureDir = argv[++i];
    } else if (arg == "--help" || arg == "-h") {
      std::cout << "usage: dg_audio_service_tests [--fixture-dir DIR]\n";
      return 0;
    } else {
      std::cout << "unknown argument: " << arg << "\n";
      return 2;
    }
  }
  std::cout << "dg_audio_service_tests fixture_dir=" << gFixtureDir << "\n";
  if (!mountFixtureRegistry()) {
    std::cout << "FATAL: cannot mount fixture registry\n";
    return 1;
  }

  struct Suite {
    const char* name;
    void (*fn)();
  };
  const Suite suites[] = {
      {"real_data", suiteRealData},
      {"catalog_validation", suiteCatalogValidation},
      {"provider", suiteProvider},
      {"init_uninitialized", suiteInitUninitialized},
      {"rings_and_rejection", suiteRingsAndRejection},
      {"bgm", suiteBgm},
      {"se_runtime", suiteSeRuntime},
      {"voice_and_ducking", suiteVoiceAndDucking},
      {"mixer_controls", suiteMixerControls},
      {"preload_and_adapters", suitePreloadAndAdapters},
      {"ps4_runtime_integration", suitePs4RuntimeIntegration},
      {"threaded_spsc_smoke", suiteThreadedSpscSmoke},
  };
  for (const Suite& suite : suites) {
    const int before = gFailures;
    const int checksBefore = gChecks;
    std::cout << "== " << suite.name << "\n";
    suite.fn();
    std::cout << (gFailures == before ? "[PASS] " : "[FAIL] ") << suite.name << " ("
              << (gChecks - checksBefore) << " checks)\n";
  }
  std::cout << (gFailures == 0 ? "ALL PASS" : "FAILURES") << " checks=" << gChecks
            << " failures=" << gFailures << "\n";
  return gFailures == 0 ? 0 : 1;
}
