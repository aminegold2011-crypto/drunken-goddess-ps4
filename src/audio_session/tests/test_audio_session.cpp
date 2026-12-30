// Host tests for the p26 PS4 audio session (dg_audio_session).
//
// Covers:
//   * device_run marker formatting/predicate and reason sanitisation;
//   * Ps4AudioSession lifecycle + error paths (owned vs borrowed AssetRegistry,
//     missing mounts/manifests, double init/open, shutdown/re-init);
//   * offline render pump: AudioService master volume, bus gain/mute, cue
//     sequence expansion for SC_* SoundCues and CS_* EventScript packages,
//     rejection/selection policies and AssetUnavailable result propagation;
//   * real cue manifest/catalog expansion (100 cues / 890 assets, nested CS
//     SoundCues, category->channel mapping) with the session;
//   * host device path over the blocking FakePs4AudioOutDevice: start/open
//     markers, captured S16 levels, master volume, bus gain/mute, SoundClass
//     mute, duck triggers, immediate runtime mute, stopAll, stop/close and
//     re-open;
//   * A/V sync transport: AudioMasterClock fed by the runtime observer,
//     VideoAudioClockBridge exposure, pause/resume freeze, seek epoch reset
//     (playing and paused), invalid seek rejection, marker clock fields.
//
// Synthetic PCM assets + packs are generated into a build directory by
// tests/audio/make_audio_service_fixture.py. No original game media is read or
// required. Host-only.

#if defined(__ORBIS__)
#error "test_audio_session.cpp is a host-only test; do not compile for PS4"
#endif

#include "assets/asset_registry.h"
#include "avsync/audio_master_clock.h"
#include "avsync/video_clock_bridge.h"
#include "dg/audio/audio_service.hpp"
#include "dg/audio/cue_controller.hpp"
#include "dg/audio/cue_manifest.hpp"
#include "dg/audio/ps4_audio_out_backend.hpp"
#include "dg/audio/ps4_audio_runtime.hpp"
#include "dg/audio/ps4_audio_session.hpp"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <filesystem>
#include <iostream>
#include <limits>
#include <memory>
#include <sstream>
#include <string>
#include <thread>
#include <utility>
#include <vector>

#ifdef DG_AUDIO_SESSION_FIXTURE_DIR
static const char* const kDefaultFixtureDir = DG_AUDIO_SESSION_FIXTURE_DIR;
#else
static const char* const kDefaultFixtureDir = "build/src/audio_session/audio_service_fixture";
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

int gChecks = 0;
int gFailures = 0;
std::string gFixtureDir = kDefaultFixtureDir;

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
    message << actualExpr << " = " << actual << ", " << expectedExpr << " = " << expected
            << ", |diff| = " << diff << " > " << epsilon;
    failMessage(file, line, message.str());
  }
}

#define CHECK(condition) checkBool((condition), #condition, __FILE__, __LINE__)
#define CHECK_EQ_INT(actual, expected) \
  checkInt(static_cast<long long>(actual), static_cast<long long>(expected), \
           #actual " == " #expected, __FILE__, __LINE__)
#define CHECK_NEAR(actual, expected, epsilon) \
  checkNear(static_cast<double>(actual), static_cast<double>(expected), \
            static_cast<double>(epsilon), #actual, #expected, __FILE__, __LINE__)

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

std::string fixturePath(const std::string& name) {
  return (std::filesystem::path(gFixtureDir) / name).string();
}

std::unique_ptr<AssetRegistry> mountFixtureRegistry() {
  auto registry = std::make_unique<AssetRegistry>();
  AssetRegistry::MountOptions options;
  options.asset_root = fixturePath("assets");
  options.manifest_name = "manifest.json";
  const dg::assets::Status st = AssetRegistry::mount(options, *registry);
  if (!st.ok()) {
    std::cout << "    fixture registry mount failed: " << st.message << "\n";
    return nullptr;
  }
  return registry;
}

Ps4AudioSessionConfig fixtureConfig(AssetRegistry* registry, size_t blockFrames = 256) {
  Ps4AudioSessionConfig cfg;
  if (registry != nullptr) {
    cfg.registry = registry;
  } else {
    cfg.mount_options.asset_root = fixturePath("assets");
    cfg.mount_options.manifest_name = "manifest.json";
  }
  cfg.cue_manifest_path = fixturePath("audio_cue_manifest.json");
  cfg.cue_catalog_path = fixturePath("audio_catalog.json");
  cfg.runtime.backend.blockFrames = blockFrames;
  cfg.runtime.backend.deviceQueueBlocks = 4;
  cfg.runtime.hostBlockingOutput = true;
  cfg.runtime.outputGain = 1.0f;
  return cfg;
}

std::vector<AudioCommandResult> drainResults(Ps4AudioSession& session) {
  std::vector<AudioCommandResult> out;
  AudioCommandResult r;
  while (session.service().pollResult(r)) out.push_back(r);
  return out;
}

size_t pumpBlocks(Ps4AudioSession& session, size_t blocks, std::vector<int16_t>* captured = nullptr,
                  uint32_t timeoutMs = 5000) {
  FakePs4AudioOutDevice& fake = session.runtime().backend().fakeDevice();
  const size_t blockFrames = session.runtime().backend().blockFrames();
  std::vector<int16_t> block(blockFrames * 2, 0);
  size_t consumed = 0;
  const auto deadline =
      std::chrono::steady_clock::now() + std::chrono::milliseconds(timeoutMs);
  while (consumed < blocks && std::chrono::steady_clock::now() < deadline) {
    if (!fake.waitForQueuedBlocks(1, 50)) continue;
    const size_t got = fake.consumeFrames(block.data(), blockFrames);
    if (got == 0) continue;
    if (captured != nullptr) captured->insert(captured->end(), block.begin(), block.end());
    ++consumed;
  }
  return consumed;
}

template <typename Pred>
bool pumpUntil(Ps4AudioSession& session, Pred&& pred, size_t maxBlocks = 64,
               uint32_t timeoutMs = 5000) {
  FakePs4AudioOutDevice& fake = session.runtime().backend().fakeDevice();
  const size_t blockFrames = session.runtime().backend().blockFrames();
  std::vector<int16_t> block(blockFrames * 2, 0);
  const auto deadline =
      std::chrono::steady_clock::now() + std::chrono::milliseconds(timeoutMs);
  for (size_t i = 0;; ++i) {
    if (pred()) return true;
    if (i >= maxBlocks || std::chrono::steady_clock::now() >= deadline) break;
    if (fake.waitForQueuedBlocks(1, 50)) {
      (void)fake.consumeFrames(block.data(), blockFrames);
    }
  }
  return pred();
}

bool allZero(const std::vector<int16_t>& samples) {
  for (int16_t s : samples) {
    if (s != 0) return false;
  }
  return true;
}

std::vector<int16_t> captureFreshBlocks(Ps4AudioSession& session, size_t blocks,
                                        size_t discardBlocks) {
  (void)pumpBlocks(session, discardBlocks, nullptr);
  std::vector<int16_t> captured;
  captured.reserve(blocks * session.runtime().backend().blockFrames() * 2);
  (void)pumpBlocks(session, blocks, &captured);
  return captured;
}

void checkBlockLevel(const std::vector<int16_t>& samples, size_t blockFrames, int16_t expectedL,
                     int16_t expectedR, int tolerance, const char* label) {
  if (samples.size() < blockFrames * 2) {
    failMessage(__FILE__, __LINE__, std::string(label) + ": capture too short");
    ++gChecks;
    return;
  }
  int worst = 0;
  for (size_t f = 0; f < blockFrames; ++f) {
    worst = std::max(worst, std::abs(static_cast<int>(samples[f * 2]) - expectedL));
    worst = std::max(worst, std::abs(static_cast<int>(samples[f * 2 + 1]) - expectedR));
  }
  ++gChecks;
  if (worst > tolerance) {
    std::ostringstream os;
    os << label << ": first frame L=" << samples[0] << " R=" << samples[1]
       << " expected L=" << expectedL << " R=" << expectedR << " tolerance=" << tolerance
       << " worst=" << worst;
    failMessage(__FILE__, __LINE__, os.str());
  }
}

// ---------------------------------------------------------------------------
// Suite 1: device_run markers
// ---------------------------------------------------------------------------

void suiteMarkers() {
  AudioDeviceMarker marker;
  marker.open = true;
  marker.running = true;
  marker.sampleRate = 48000;
  marker.channels = 2;
  marker.deviceErrors = 0;
  marker.clockMaster = "audio-samples";
  CHECK(audioDeviceMarkerPassed(marker));
  const std::string line = formatAudioDeviceMarker(marker);
  CHECK(line.rfind("audio: open=true running=true sampleRate=48000 channels=2 deviceErrors=0 ",
                   0) == 0);
  CHECK(line.find("clockMaster=audio-samples") != std::string::npos);
  CHECK(line.find("cues=0") != std::string::npos);

  AudioDeviceMarker bad = marker;
  bad.open = false;
  CHECK(!audioDeviceMarkerPassed(bad));
  bad = marker;
  bad.running = false;
  CHECK(!audioDeviceMarkerPassed(bad));
  bad = marker;
  bad.sampleRate = 44100;
  CHECK(!audioDeviceMarkerPassed(bad));
  bad = marker;
  bad.channels = 1;
  CHECK(!audioDeviceMarkerPassed(bad));
  bad = marker;
  bad.deviceErrors = 1;
  CHECK(!audioDeviceMarkerPassed(bad));
  const std::string badLine = formatAudioDeviceMarker(bad);
  CHECK(badLine.find("deviceErrors=1 ") != std::string::npos);

  AudioDeviceMarker weird = marker;
  weird.clockMaster = "platform timer";
  CHECK(formatAudioDeviceMarker(weird).find("clockMaster=platform_timer") != std::string::npos);

  CHECK(formatAudioFailureMarker("") == "audio: RESULT FAIL reason=unknown");
  CHECK(formatAudioFailureMarker("open failed: x/y\nz") ==
        "audio: RESULT FAIL reason=open_failed__x_y_z");
  CHECK(formatAudioCleanupMarker(true, "device_mode") ==
        "cleanup: RESULT PASS audio_closed=1 audio_stopped=1 detail=device_mode");
  CHECK(formatAudioCleanupMarker(true).rfind("cleanup: RESULT PASS audio_closed=1", 0) == 0);
  CHECK(formatAudioCleanupMarker(false, "x y").rfind("cleanup: RESULT FAIL audio_closed=0", 0) == 0);
}

// ---------------------------------------------------------------------------
// Suite 2: lifecycle + init errors
// ---------------------------------------------------------------------------

void suiteLifecycle() {
  // ---- default-constructed session: not initialized, all operations rejected
  {
    Ps4AudioSession session;
    CHECK(!session.isInitialized());
    CHECK(!session.isOpen());
    CHECK(!session.isRunning());
    CHECK(!session.isPaused());
    CHECK(!session.ownsRegistry());
    CHECK(session.registry() == nullptr);
    std::string err = "sentinel";
    CHECK(!session.open(&err));
    CHECK(err.find("not initialized") != std::string::npos);
    err = "sentinel";
    CHECK(!session.start(&err));
    CHECK(err.find("not open") != std::string::npos);
    err = "sentinel";
    CHECK(!session.setPaused(true, &err));
    CHECK(err.find("not open") != std::string::npos);
    err = "sentinel";
    CHECK(!session.seek(1.0, &err));
    CHECK(err.find("not open") != std::string::npos);
    CHECK(!session.waitForRenderedFrames(1, 20));
    CHECK_EQ_INT(session.playSe("SC_ClickButton"), kInvalidAudioRequestId);
    const CueExpansion missing = session.expandCue("SC_ClickButton");
    CHECK(!missing.known);
    CHECK(missing.assets.empty());
    const CueStepReport step = session.playCue("SC_ClickButton");
    CHECK(step.source == "unavailable");
    CHECK_EQ_INT(step.requested, 0);
    CHECK_EQ_INT(step.rejected, 1);
    // Offline render on an uninitialized session is a silent no-op.
    std::vector<float> buf(16, 1.0f);
    session.renderOffline(buf.data(), 8);
    session.shutdown();
    session.stop();
    session.close();
    CHECK(!session.isInitialized());
  }

  // ---- owned registry mount from fixture, init/open/start/stop/close/shutdown
  {
    Ps4AudioSessionConfig cfg = fixtureConfig(nullptr, 256);
    Ps4AudioSession session(std::move(cfg));
    std::string err;
    CHECK(session.init(&err));
    CHECK(err.empty());
    CHECK(session.isInitialized());
    CHECK(session.ownsRegistry());
    CHECK(session.registry() != nullptr && session.registry()->mounted());
    CHECK_EQ_INT(session.manifest().cues().size(), 7);
    CHECK_EQ_INT(session.manifest().assets().size(), 11);
    const AudioDeviceMarker initMarker = session.makeDeviceMarker();
    CHECK_EQ_INT(initMarker.manifestCues, 7);
    CHECK_EQ_INT(initMarker.manifestScCues, 6);
    CHECK_EQ_INT(initMarker.manifestCsCues, 1);
    CHECK_EQ_INT(initMarker.manifestAssets, 11);
    CHECK(!initMarker.open);
    CHECK(!initMarker.running);
    CHECK(!audioDeviceMarkerPassed(initMarker));

    // double init rejected
    err = "sentinel";
    CHECK(!session.init(&err));
    CHECK(err.find("already initialized") != std::string::npos);

    CHECK(session.open(&err));
    CHECK(err.empty());
    CHECK(session.isOpen());
    CHECK(!session.isRunning());
    const AudioDeviceMarker openMarker = session.makeDeviceMarker();
    CHECK(openMarker.open);
    CHECK(!openMarker.running);
    CHECK(!audioDeviceMarkerPassed(openMarker));
    // double open rejected
    err = "sentinel";
    CHECK(!session.open(&err));
    CHECK(err.find("already open") != std::string::npos);

    CHECK(session.start(&err));
    CHECK(err.empty());
    CHECK(session.isRunning());
    CHECK(session.masterClock().isRunning());
    CHECK(!session.isPaused());
    // double start rejected
    err = "sentinel";
    CHECK(!session.start(&err));
    CHECK(err.find("already running") != std::string::npos);

    PlayOptions fade0;
    fade0.fadeInMs = 0.0f;
    CHECK(session.playSe("SC_ClickButton", fade0) != kInvalidAudioRequestId);
    CHECK(session.waitForRenderedFrames(256, 5000));
    CHECK(pumpUntil(session, [&] { return !drainResults(session).empty(); }, 32));
    std::vector<int16_t> captured;
    captured.reserve(256 * 2);
    CHECK_EQ_INT(pumpBlocks(session, 1, &captured), 1);
    CHECK_EQ_INT(captured.size(), 512);

    const AudioDeviceMarker runMarker = session.makeDeviceMarker();
    CHECK(runMarker.open);
    CHECK(runMarker.running);
    CHECK_EQ_INT(runMarker.sampleRate, 48000);
    CHECK_EQ_INT(runMarker.channels, 2);
    CHECK_EQ_INT(runMarker.deviceErrors, 0);
    CHECK_EQ_INT(runMarker.blockFrames, 256);
    CHECK(runMarker.muted == false);
    CHECK_NEAR(runMarker.masterVolume, 1.0, 1e-6);
    CHECK(runMarker.clockMaster == "audio-samples");
    CHECK(audioDeviceMarkerPassed(runMarker));
    CHECK(runMarker.framesRendered > 0);
    CHECK(runMarker.framesSubmitted > 0);

    session.stop();
    CHECK(!session.isRunning());
    CHECK(session.isOpen());
    session.close();
    CHECK(!session.isOpen());
    CHECK(!session.isRunning());
    CHECK(formatAudioCleanupMarker(!session.isOpen(), "device_mode")
              .rfind("cleanup: RESULT PASS", 0) == 0);
    session.shutdown();
    CHECK(!session.isInitialized());
    CHECK(!session.ownsRegistry());
    CHECK(session.registry() == nullptr);

    // re-init after shutdown works
    Ps4AudioSessionConfig cfg2 = fixtureConfig(nullptr, 256);
    Ps4AudioSession session2(std::move(cfg2));
    CHECK(session2.init(&err));
    CHECK(session2.isInitialized());
    session2.shutdown();
  }

  // ---- borrowed registry survives shutdown
  {
    auto registry = mountFixtureRegistry();
    CHECK(registry != nullptr);
    Ps4AudioSessionConfig cfg = fixtureConfig(registry.get(), 256);
    Ps4AudioSession session(std::move(cfg));
    CHECK(session.init(nullptr));
    CHECK(!session.ownsRegistry());
    CHECK(session.registry() == registry.get());
    session.shutdown();
    CHECK(!session.isInitialized());
    CHECK(registry->mounted());
  }

  // ---- init failures
  {
    Ps4AudioSessionConfig cfg;
    cfg.mount_options.asset_root = fixturePath("does_not_exist");
    cfg.cue_manifest_path = fixturePath("audio_cue_manifest.json");
    cfg.cue_catalog_path = fixturePath("audio_catalog.json");
    Ps4AudioSession session(std::move(cfg));
    std::string err;
    CHECK(!session.init(&err));
    CHECK(err.find("mount failed") != std::string::npos);
    CHECK(!session.isInitialized());
    CHECK(!session.ownsRegistry());
    CHECK(session.registry() == nullptr);
  }
  {
    auto registry = mountFixtureRegistry();
    CHECK(registry != nullptr);
    Ps4AudioSessionConfig cfg = fixtureConfig(registry.get(), 256);
    cfg.cue_manifest_path = fixturePath("missing_manifest.json");
    Ps4AudioSession session(std::move(cfg));
    std::string err;
    CHECK(!session.init(&err));
    CHECK(err.rfind("audio session: ", 0) == 0);
    CHECK(err.find("manifest") != std::string::npos);
    CHECK(!session.isInitialized());
    // borrowed registry is untouched on failure
    CHECK(registry->mounted());
  }
  {
    // Owned registry mount succeeds but service init fails -> owned registry
    // must be released.
    Ps4AudioSessionConfig cfg = fixtureConfig(nullptr, 256);
    cfg.cue_catalog_path = fixturePath("missing_catalog.json");
    Ps4AudioSession session(std::move(cfg));
    std::string err;
    CHECK(!session.init(&err));
    CHECK(err.find("catalog") != std::string::npos);
    CHECK(!session.isInitialized());
    CHECK(!session.ownsRegistry());
    CHECK(session.registry() == nullptr);
  }
  {
    // Non-finite master volume rejected by AudioService init, propagated.
    auto registry = mountFixtureRegistry();
    Ps4AudioSessionConfig cfg = fixtureConfig(registry.get(), 256);
    cfg.master_volume = std::numeric_limits<float>::quiet_NaN();
    Ps4AudioSession session(std::move(cfg));
    std::string err;
    CHECK(!session.init(&err));
    CHECK(err.find("masterVolume") != std::string::npos);
    CHECK(!session.isInitialized());
  }
}

// ---------------------------------------------------------------------------
// Suite 3: cue expansion + sequence driver (fixture, offline)
// ---------------------------------------------------------------------------

void suiteCueExpansionAndSequence() {
  auto registry = mountFixtureRegistry();
  CHECK(registry != nullptr);
  Ps4AudioSession session(fixtureConfig(registry.get(), 256));
  CHECK(session.init(nullptr));

  // ---- SC expansion
  {
    const CueExpansion sc = session.expandCue("SC_ClickButton");
    CHECK(sc.known);
    CHECK(sc.sound_cue);
    CHECK(!sc.event_script);
    CHECK(sc.delegated_to_controller);
    CHECK_EQ_INT(sc.assets.size(), 1);
    if (sc.assets.size() == 1) {
      CHECK(sc.assets[0].asset_id == "se/ClickButton");
      CHECK(sc.assets[0].channel == CueChannel::Se);
    }
    CHECK(sc.nested_cues.empty());
    CHECK(sc.missing_assets.empty());
  }
  {
    const CueExpansion sc = session.expandCue("SC_ClickVariants");
    CHECK(sc.known && sc.sound_cue && sc.delegated_to_controller);
    CHECK_EQ_INT(sc.assets.size(), 2);
    if (sc.assets.size() == 2) {
      CHECK(sc.assets[0].asset_id == "se/ClickButton");
      CHECK(sc.assets[1].asset_id == "se/YourMemoOpen");
      CHECK(sc.assets[0].channel == CueChannel::Se);
      CHECK(sc.assets[1].channel == CueChannel::Se);
    }
  }
  {
    const CueExpansion sc = session.expandCue("SC_LoopBgm");
    CHECK(sc.known && sc.sound_cue);
    CHECK_EQ_INT(sc.assets.size(), 1);
    if (sc.assets.size() == 1) {
      CHECK(sc.assets[0].asset_id == "bgm/LoopBgm");
      CHECK(sc.assets[0].channel == CueChannel::Bgm);
    }
  }
  {
    const CueExpansion sc = session.expandCue("SC_Me");
    CHECK(sc.known && sc.sound_cue);
    CHECK_EQ_INT(sc.assets.size(), 1);
    if (sc.assets.size() == 1) {
      CHECK(sc.assets[0].asset_id == "me/Me001");
      CHECK(sc.assets[0].channel == CueChannel::Me);
    }
  }

  // ---- CS expansion: direct refs (bgm, se, me, voice) + nested SC variants,
  //      deduplicated in manifest order.
  {
    const CueExpansion cs = session.expandCue("CS_MixedEvent");
    CHECK(cs.known);
    CHECK(!cs.sound_cue);
    CHECK(cs.event_script);
    CHECK(!cs.delegated_to_controller);
    CHECK_EQ_INT(cs.assets.size(), 3);
    if (cs.assets.size() == 3) {
      CHECK(cs.assets[0].asset_id == "bgm/LoopBgm");
      CHECK(cs.assets[0].channel == CueChannel::Bgm);
      CHECK(cs.assets[1].asset_id == "se/ClickButton");
      CHECK(cs.assets[1].channel == CueChannel::Se);
      CHECK(cs.assets[2].asset_id == "se/YourMemoOpen");
      CHECK(cs.assets[2].channel == CueChannel::Se);
    }
    CHECK_EQ_INT(cs.nested_cues.size(), 1);
    if (cs.nested_cues.size() == 1) CHECK(cs.nested_cues[0] == "SC_ClickVariants");
    CHECK(cs.missing_assets.empty());
    CHECK(cs.missing_nested_cues.empty());
  }
  {
    const CueExpansion unknown = session.expandCue("SC_NotACue");
    CHECK(!unknown.known);
    CHECK(!unknown.sound_cue);
    CHECK(!unknown.event_script);
    CHECK(unknown.assets.empty());
  }
  CHECK(std::string(cueChannelName(CueChannel::Auto)) == "auto");
  CHECK(std::string(cueChannelName(CueChannel::Bgm)) == "bgm");
  CHECK(std::string(cueChannelName(CueChannel::Se)) == "se");
  CHECK(std::string(cueChannelName(CueChannel::Me)) == "me");
  CHECK(std::string(cueChannelName(CueChannel::Voice)) == "voice");

  // ---- sequence report: 4 SC + 1 CS + 1 unknown
  {
    CuePlayOptions opts;
    opts.play.fadeInMs = 0.0f;
    const std::vector<std::string> sequence = {
        "SC_ClickButton", "SC_LoopBgm", "SC_ClickVariants", "SC_Me", "CS_MixedEvent",
        "SC_DoesNotExist"};
    const CueSequenceReport report = session.playCues(sequence, opts);
    CHECK_EQ_INT(report.total_cues, 6);
    CHECK_EQ_INT(report.sc_cues, 4);
    CHECK_EQ_INT(report.cs_cues, 1);
    CHECK_EQ_INT(report.unknown_cues, 1);
    CHECK_EQ_INT(report.total_candidates, 8); // 1+1+2+1+3
    CHECK_EQ_INT(report.total_planned, 6);     // 4 SC + 2 CS (one per channel)
    CHECK_EQ_INT(report.total_requested, 6);
    CHECK_EQ_INT(report.total_rejected, 0);
    CHECK_EQ_INT(report.request_ids.size(), 6);
    CHECK_EQ_INT(report.by_channel[0], 0);
    CHECK_EQ_INT(report.by_channel[1], 2); // SC_LoopBgm + CS bgm
    CHECK_EQ_INT(report.by_channel[2], 3); // SC_ClickButton + SC_ClickVariants + CS se
    CHECK_EQ_INT(report.by_channel[3], 1); // SC_Me
    CHECK_EQ_INT(report.by_channel[4], 0);
    CHECK_EQ_INT(report.steps.size(), 6);
    if (report.steps.size() == 6) {
      CHECK(report.steps[0].source == "SC");
      CHECK(report.steps[0].channel == CueChannel::Se);
      CHECK_EQ_INT(report.steps[0].candidates, 1);
      CHECK_EQ_INT(report.steps[0].requested, 1);
      CHECK(report.steps[2].source == "SC");
      CHECK_EQ_INT(report.steps[2].candidates, 2);
      CHECK_EQ_INT(report.steps[2].requested, 1); // variant selection delegated
      CHECK(report.steps[4].source == "CS");
      CHECK(report.steps[4].channel == CueChannel::Auto);
      CHECK_EQ_INT(report.steps[4].candidates, 3);
      CHECK_EQ_INT(report.steps[4].planned, 2);
      CHECK_EQ_INT(report.steps[4].requested, 2);
      CHECK(report.steps[5].source == "unknown");
      CHECK_EQ_INT(report.steps[5].requested, 0);
    }

    // Offline render executes the 6 requests: SE pool 4 in the fixture; 2 SE
    // from the SC steps + 1 SE from CS + 1 ME => fits; BGM crossfades.
    std::vector<float> block(256 * 2, 0.0f);
    size_t nonzero = 0;
    double peak = 0.0;
    for (size_t b = 0; b < 24; ++b) {
      session.renderOffline(block.data(), 256);
      for (float v : block) {
        if (v != 0.0f) ++nonzero;
        peak = std::max(peak, std::fabs(static_cast<double>(v)));
      }
    }
    CHECK(nonzero > 0);
    CHECK(peak > 0.1);
    const std::vector<AudioCommandResult> results = drainResults(session);
    CHECK_EQ_INT(results.size(), 6);
    size_t okCount = 0;
    size_t failedCount = 0;
    for (const AudioCommandResult& r : results) {
      if (r.ok) {
        ++okCount;
      } else {
        ++failedCount;
        std::cout << "    unexpected failed result kind="
                  << audioCommandKindName(r.kind) << " status=" << cueStatusName(r.status)
                  << " cue=" << r.resolvedCueName << " asset=" << r.resolvedAssetId << "\n";
      }
    }
    CHECK_EQ_INT(okCount, 6);
    CHECK_EQ_INT(failedCount, 0);
    const AudioServiceStats st = session.serviceStats();
    CHECK_EQ_INT(st.playRequests, 6);
    CHECK_EQ_INT(st.playOk, 6);
    CHECK_EQ_INT(st.playFailures, 0);
    CHECK_EQ_INT(st.commandsDropped, 0);
    CHECK_EQ_INT(st.commandsRejected, 0);
  }

  // ---- CS selection policies
  {
    CuePlayOptions opts;
    opts.play.fadeInMs = 0.0f;
    opts.cs_max_assets_per_channel = 0;
    const CueStepReport none = session.playCue("CS_MixedEvent", opts);
    CHECK_EQ_INT(none.candidates, 3);
    CHECK_EQ_INT(none.planned, 0);
    CHECK_EQ_INT(none.requested, 0);
    CHECK_EQ_INT(none.rejected, 0);

    opts.cs_max_assets_per_channel = std::numeric_limits<size_t>::max();
    const CueStepReport all = session.playCue("CS_MixedEvent", opts);
    CHECK_EQ_INT(all.planned, 3);
    CHECK_EQ_INT(all.requested, 3);
    CHECK_EQ_INT(all.rejected, 0);

    opts.cs_max_assets_per_channel = 0; // ignored when explicit selection is set
    opts.cs_select_assets = {"se/YourMemoOpen", "se/NotThere"};
    const CueStepReport sel = session.playCue("CS_MixedEvent", opts);
    CHECK_EQ_INT(sel.planned, 2);
    CHECK_EQ_INT(sel.requested, 1);
    CHECK_EQ_INT(sel.rejected, 1);

    // duplicate explicit selections are counted once
    opts.cs_select_assets = {"se/YourMemoOpen", "se/YourMemoOpen"};
    const CueStepReport dup = session.playCue("CS_MixedEvent", opts);
    CHECK_EQ_INT(dup.planned, 1);
    CHECK_EQ_INT(dup.requested, 1);

    std::vector<float> block(256 * 2, 0.0f);
    for (size_t b = 0; b < 4; ++b) session.renderOffline(block.data(), 256);
    const std::vector<AudioCommandResult> results = drainResults(session);
    // 3 (all) + 1 (sel valid) + 1 (dup) = 5 requests. The third simultaneous
    // se/YourMemoOpen (all + sel + dup) exceeds the fixture SE pool per-cue
    // cap of 2 (mix.se_pool_max_per_cue), so it is rejected by AudioService.
    CHECK_EQ_INT(results.size(), 5);
    size_t okCount = 0;
    size_t failCount = 0;
    bool failedCueLimit = false;
    for (const AudioCommandResult& r : results) {
      if (r.ok) {
        ++okCount;
      } else {
        ++failCount;
        if (r.kind == AudioCommandKind::PlaySe &&
            r.status == CueStatus::PerCueLimit &&
            std::string(r.resolvedAssetId) == "se/YourMemoOpen") {
          failedCueLimit = true;
        }
      }
    }
    CHECK_EQ_INT(okCount, 4);
    CHECK_EQ_INT(failCount, 1);
    CHECK(failedCueLimit);
  }

  // ---- ghost asset (in manifest/catalog, missing from registry): request is
  //      accepted at the boundary, result reports AssetUnavailable.
  {
    const AudioRequestId req = session.playSe("SC_Ghost");
    CHECK(req != kInvalidAudioRequestId);
    std::vector<float> block(256 * 2, 0.0f);
    session.renderOffline(block.data(), 256);
    const std::vector<AudioCommandResult> results = drainResults(session);
    CHECK_EQ_INT(results.size(), 1);
    if (results.size() == 1) {
      CHECK(!results[0].ok);
      CHECK(results[0].kind == AudioCommandKind::PlaySe);
      CHECK(results[0].status == CueStatus::AssetUnavailable);
      CHECK(std::string(results[0].resolvedAssetId) == "se/GhostAsset");
    }
    CHECK_EQ_INT(session.serviceStats().assetUnavailable, 1);
  }

  // ---- offline master volume + bus gain/mute (exact fixture constants)
  {
    auto reg2 = mountFixtureRegistry();
    Ps4AudioSession s2(fixtureConfig(reg2.get(), 256));
    CHECK(s2.init(nullptr));
    std::vector<float> block(256 * 2, 0.0f);
    // SC_ClickButton constant L=16384/32767 R=8192/32767 for 480 frames.
    PlayOptions fade0;
    fade0.fadeInMs = 0.0f;
    CHECK(s2.setMasterVolume(0.5f) != kInvalidAudioRequestId);
    CHECK_NEAR(s2.masterVolume(), 0.5, 1e-7);
    CHECK(s2.playSe("SC_ClickButton", fade0) != kInvalidAudioRequestId);
    s2.renderOffline(block.data(), 256);
    const double clickL = 16384.0 / 32767.0;
    const double clickR = 8192.0 / 32767.0;
    CHECK_NEAR(block[0], clickL * 0.5, 1e-5);
    CHECK_NEAR(block[1], clickR * 0.5, 1e-5);
    CHECK_NEAR(block[2 * 255], clickL * 0.5, 1e-5);
    CHECK_NEAR(block[2 * 255 + 1], clickR * 0.5, 1e-5);

    // Bus mute silences subsequent SE output.
    CHECK(s2.setBusMuted(BusId::SFX, true) != kInvalidAudioRequestId);
    CHECK(s2.playSe("SC_ClickButton", fade0) != kInvalidAudioRequestId);
    std::fill(block.begin(), block.end(), 1.0f);
    s2.renderOffline(block.data(), 256);
    double worst = 0.0;
    for (float v : block) worst = std::max(worst, std::fabs(static_cast<double>(v)));
    CHECK_NEAR(worst, 0.0, 0.0);
    // Bus unmute restores.
    CHECK(s2.setBusMuted(BusId::SFX, false) != kInvalidAudioRequestId);
    CHECK(s2.playSe("SC_ClickButton", fade0) != kInvalidAudioRequestId);
    s2.renderOffline(block.data(), 64);
    CHECK_NEAR(block[0], clickL * 0.5, 1e-5);
    // Invalid master volume is rejected at the API boundary (returns 0) and
    // leaves the desired gain unchanged.
    CHECK_EQ_INT(s2.setMasterVolume(std::numeric_limits<float>::quiet_NaN()),
                 kInvalidAudioRequestId);
    CHECK_NEAR(s2.masterVolume(), 0.5, 1e-7);
    CHECK_EQ_INT(s2.serviceStats().commandsRejected, 1);
  }
}

// ---------------------------------------------------------------------------
// Suite 4: real committed cue manifest through the session
// ---------------------------------------------------------------------------

void suiteRealManifest() {
  auto registry = mountFixtureRegistry();
  CHECK(registry != nullptr);
  Ps4AudioSessionConfig cfg = fixtureConfig(registry.get(), 256);
  cfg.cue_manifest_path = kRealManifestPath;
  cfg.cue_catalog_path = kRealCatalogPath;
  Ps4AudioSession session(std::move(cfg));
  std::string err;
  CHECK(session.init(&err));
  if (!err.empty()) std::cout << "    real manifest init error: " << err << "\n";
  CHECK(session.isInitialized());
  CHECK_EQ_INT(session.manifest().cues().size(), 100);
  CHECK_EQ_INT(session.manifest().assets().size(), 890);

  const AudioDeviceMarker marker = session.makeDeviceMarker();
  CHECK_EQ_INT(marker.manifestCues, 100);
  CHECK_EQ_INT(marker.manifestScCues, 5);
  CHECK_EQ_INT(marker.manifestCsCues, 95);
  CHECK_EQ_INT(marker.manifestAssets, 890);

  // Every manifest cue expands with zero missing assets/nested cues.
  size_t totalMissing = 0;
  size_t totalNestedMissing = 0;
  size_t scCount = 0;
  size_t csCount = 0;
  for (const auto& kv : session.manifest().cues()) {
    const CueExpansion ex = session.expandCue(kv.first);
    if (!ex.known) ++totalMissing;
    if (ex.sound_cue) ++scCount;
    if (ex.event_script) ++csCount;
    totalMissing += ex.missing_assets.size();
    totalNestedMissing += ex.missing_nested_cues.size();
  }
  CHECK_EQ_INT(scCount, 5);
  CHECK_EQ_INT(csCount, 95);
  CHECK_EQ_INT(totalMissing, 0);
  CHECK_EQ_INT(totalNestedMissing, 0);

  // SC_MainGame_Board_Count_Down: 9 SE variants.
  {
    const CueExpansion ex = session.expandCue("SC_MainGame_Board_Count_Down");
    CHECK(ex.known && ex.sound_cue && ex.delegated_to_controller);
    CHECK_EQ_INT(ex.assets.size(), 9);
    for (const CueAssetRef& ref : ex.assets) CHECK(ref.channel == CueChannel::Se);
  }
  // SC_bgm010_Once: single BGM variant bgm/bgm010.
  {
    const CueExpansion ex = session.expandCue("SC_bgm010_Once");
    CHECK(ex.known && ex.sound_cue);
    CHECK_EQ_INT(ex.assets.size(), 1);
    if (ex.assets.size() == 1) {
      CHECK(ex.assets[0].asset_id == "bgm/bgm010");
      CHECK(ex.assets[0].channel == CueChannel::Bgm);
    }
  }
  // CS_EVENT_END02_00: nested SC_bgm010_Once brings bgm/bgm010.
  {
    const CueExpansion ex = session.expandCue("CS_EVENT_END02_00");
    CHECK(ex.known && ex.event_script);
    bool hasNested = false;
    for (const std::string& n : ex.nested_cues) {
      if (n == "SC_bgm010_Once") hasNested = true;
    }
    CHECK(hasNested);
    bool hasBgm010 = false;
    for (const CueAssetRef& ref : ex.assets) {
      if (ref.asset_id == "bgm/bgm010" && ref.channel == CueChannel::Bgm) hasBgm010 = true;
    }
    CHECK(hasBgm010);
  }
  // CS_Battle_Lose: bgm 1 + se 1 + me 1 + voice 7 = 10 candidates.
  {
    const CueExpansion ex = session.expandCue("CS_Battle_Lose");
    CHECK(ex.known && ex.event_script);
    CHECK_EQ_INT(ex.assets.size(), 10);
    size_t bgm = 0, se = 0, me = 0, voice = 0, autoCount = 0;
    for (const CueAssetRef& ref : ex.assets) {
      switch (ref.channel) {
        case CueChannel::Bgm: ++bgm; break;
        case CueChannel::Se: ++se; break;
        case CueChannel::Me: ++me; break;
        case CueChannel::Voice: ++voice; break;
        default: ++autoCount; break;
      }
    }
    CHECK_EQ_INT(bgm, 1);
    CHECK_EQ_INT(se, 1);
    CHECK_EQ_INT(me, 1);
    CHECK_EQ_INT(voice, 7);
    CHECK_EQ_INT(autoCount, 0);
  }
  // CS_Battle_Draw: me 1 + voice 5 = 6 candidates.
  {
    const CueExpansion ex = session.expandCue("CS_Battle_Draw");
    CHECK_EQ_INT(ex.assets.size(), 6);
  }
  // Sequence over real names: report counting matches expansions (no render,
  // so asset availability is irrelevant to the reporting assertions).
  {
    CuePlayOptions opts;
    opts.cs_max_assets_per_channel = 1;
    const CueSequenceReport report = session.playCues(
        {"SC_bgm010_Once", "CS_Trick_MadnessBell", "CS_Battle_Lose", "CS_Nope"});
    CHECK_EQ_INT(report.total_cues, 4);
    CHECK_EQ_INT(report.sc_cues, 1);
    CHECK_EQ_INT(report.cs_cues, 2);
    CHECK_EQ_INT(report.unknown_cues, 1);
    // candidates: 1 + 1 + 10; planned: 1 (SC) + 1 (CS se) + 4 (CS bgm/se/me/voice,
    // one candidate per channel in manifest order)
    CHECK_EQ_INT(report.total_candidates, 12);
    CHECK_EQ_INT(report.total_planned, 6);
    CHECK_EQ_INT(report.total_requested, 6);
    CHECK_EQ_INT(report.by_channel[1], 2); // SC BGM + CS_Battle_Lose bgm
    CHECK_EQ_INT(report.by_channel[2], 2); // CS_Trick_MadnessBell se + CS_Battle_Lose se
    CHECK_EQ_INT(report.by_channel[3], 1); // CS_Battle_Lose me
    CHECK_EQ_INT(report.by_channel[4], 1); // first CS_Battle_Lose voice candidate (1 per channel)
    const std::vector<AudioCommandResult> results = drainResults(session);
    CHECK(results.empty()); // nothing rendered offline: no results yet
  }
}

// ---------------------------------------------------------------------------
// Suite 5: host device path (blocking fake AudioOut device)
// ---------------------------------------------------------------------------

void suiteDevicePath() {
  // ---- exact captured S16 click through runtime -> backend -> fake device
  {
    auto registry = mountFixtureRegistry();
    Ps4AudioSession session(fixtureConfig(registry.get(), 256));
    CHECK(session.init(nullptr));
    std::string err;
    CHECK(session.open(&err));
    CHECK(session.start(&err));
    CHECK(session.isRunning());
    PlayOptions fade0;
    fade0.fadeInMs = 0.0f;
    const AudioRequestId req = session.playSe("SC_ClickButton", fade0);
    CHECK(req != kInvalidAudioRequestId);
    // The audio thread runs ahead of the fake device queue: blocks rendered
    // before the PlaySe command is drained are silence. Scan consumed blocks
    // until the first non-silent one; that is click block 0 (480-frame
    // constant asset, so frames 0..255 are the first rendered block).
    std::vector<int16_t> first;
    {
      FakePs4AudioOutDevice& fake = session.runtime().backend().fakeDevice();
      std::vector<int16_t> block(256 * 2, 0);
      const auto deadline =
          std::chrono::steady_clock::now() + std::chrono::milliseconds(5000);
      while (first.empty() && std::chrono::steady_clock::now() < deadline) {
        if (!fake.waitForQueuedBlocks(1, 50)) continue;
        std::fill(block.begin(), block.end(), 0);
        (void)fake.consumeFrames(block.data(), 256);
        if (!allZero(block)) first = block;
      }
    }
    checkBlockLevel(first, 256, 16384, 8192, 3, "click block 0");
    // The following block carries click frames 256..479 then trailing silence.
    {
      FakePs4AudioOutDevice& fake = session.runtime().backend().fakeDevice();
      std::vector<int16_t> next(256 * 2, 0);
      CHECK(fake.waitForQueuedBlocks(1, 500));
      (void)fake.consumeFrames(next.data(), 256);
      CHECK_EQ_INT(next[0], 16384);
      CHECK_EQ_INT(next[1], 8192);
      CHECK_EQ_INT(next[2 * 223], 16384); // frame 256+223=479: last click frame
      CHECK_EQ_INT(next[2 * 223 + 1], 8192);
      CHECK_EQ_INT(next[2 * 224], 0);     // frame 256+224=480: past click end
      CHECK_EQ_INT(next[2 * 224 + 1], 0);
    }
    // Result polling (drain results while pumping until present).
    std::vector<AudioCommandResult> results;
    CHECK(pumpUntil(
        session,
        [&] {
          for (const AudioCommandResult& r : drainResults(session)) results.push_back(r);
          return !results.empty();
        },
        32));
    CHECK(!results.empty());
    if (!results.empty()) {
      CHECK(results[0].requestId == req);
      CHECK(results[0].ok);
      CHECK(results[0].kind == AudioCommandKind::PlaySe);
      CHECK(results[0].status == CueStatus::Ok);
      CHECK(std::string(results[0].resolvedAssetId) == "se/ClickButton");
      CHECK(std::string(results[0].resolvedCueName) == "SC_ClickButton");
      CHECK(results[0].playbackId != 0);
    }
    const AudioDeviceMarker marker = session.makeDeviceMarker();
    CHECK(audioDeviceMarkerPassed(marker));
    CHECK_EQ_INT(marker.playRequests, 1);
    CHECK_EQ_INT(marker.playOk, 1);
    CHECK_EQ_INT(marker.playFailures, 0);
    CHECK(marker.framesRendered > 0);
    CHECK(marker.framesSubmitted > 0);
    CHECK_EQ_INT(marker.underrunEvents, 0);
    CHECK_EQ_INT(marker.commandsDropped, 0);

    session.stop();
    CHECK(!session.isRunning());
    session.close();
    CHECK(!session.isOpen());
    CHECK(!audioDeviceMarkerPassed(session.makeDeviceMarker()));
    session.shutdown();
    CHECK(!session.isInitialized());
  }

  // ---- continuous BGM loop: master volume, bus gain/mute, SoundClass mute,
  //      duck triggers, runtime immediate mute, stopAll, re-open
  {
    auto registry = mountFixtureRegistry();
    Ps4AudioSession session(fixtureConfig(registry.get(), 256));
    CHECK(session.init(nullptr));
    std::string err;
    CHECK(session.open(&err));
    CHECK(session.start(&err));
    PlayOptions fade0;
    fade0.fadeInMs = 0.0f;
    fade0.fadeOutMs = 0.0f;
    CuePlayOptions cueOpts;
    cueOpts.play = fade0;
    // The fixture's SC_LoopBgm SoundCue is mode=once (matching the original
    // SC_bgm*_Once cues); force looping so the 3000-frame constant BGM asset
    // keeps playing throughout the mixing checks below.
    cueOpts.play.loop = LoopMode::ForceLoop;
    const CueStepReport bgmStep = session.playCue("SC_LoopBgm", cueOpts);
    CHECK_EQ_INT(bgmStep.requested, 1);
    CHECK(pumpUntil(session, [&] { return session.serviceStats().playOk >= 1; }, 32));
    // Stale blocks in flight: up to deviceQueueBlocks queued + 1 rendered block
    // waiting on the blocking device output. Discard 5 after the command has
    // been applied, then capture a block rendered with the new state.
    constexpr size_t kStaleBlocks = 5;
    std::vector<int16_t> block = captureFreshBlocks(session, 1, kStaleBlocks);
    checkBlockLevel(block, 256, 16384, 16384, 3, "bgm full volume");

    // Master volume 0.5 (AudioService post-mix) halves the constant BGM.
    uint64_t appliedBefore = session.serviceStats().commandsApplied;
    CHECK(session.setMasterVolume(0.5f) != kInvalidAudioRequestId);
    CHECK(pumpUntil(session,
                    [&] { return session.serviceStats().commandsApplied > appliedBefore; }, 32));
    block = captureFreshBlocks(session, 1, kStaleBlocks);
    checkBlockLevel(block, 256, 8192, 8192, 3, "bgm master 0.5");
    const Ps4AudioTelemetry tHalf = session.runtimeTelemetry();
    CHECK_NEAR(tHalf.outputGain, 1.0, 1e-6); // runtime outputGain stays 1.0; service owns gain
    // Restore master volume 1.0.
    appliedBefore = session.serviceStats().commandsApplied;
    CHECK(session.setMasterVolume(1.0f) != kInvalidAudioRequestId);
    CHECK(pumpUntil(session,
                    [&] { return session.serviceStats().commandsApplied > appliedBefore; }, 32));
    block = captureFreshBlocks(session, 1, kStaleBlocks);
    checkBlockLevel(block, 256, 16384, 16384, 3, "bgm master 1.0 restored");

    // Bus gain 0.0 -> exact silence inside AudioService; restore 1.0.
    appliedBefore = session.serviceStats().commandsApplied;
    CHECK(session.setBusGain(BusId::BGM, 0.0f) != kInvalidAudioRequestId);
    CHECK(pumpUntil(session,
                    [&] { return session.serviceStats().commandsApplied > appliedBefore; }, 32));
    block = captureFreshBlocks(session, 1, kStaleBlocks);
    CHECK(allZero(block));
    appliedBefore = session.serviceStats().commandsApplied;
    CHECK(session.setBusGain(BusId::BGM, 1.0f) != kInvalidAudioRequestId);
    CHECK(pumpUntil(session,
                    [&] { return session.serviceStats().commandsApplied > appliedBefore; }, 32));
    block = captureFreshBlocks(session, 1, kStaleBlocks);
    checkBlockLevel(block, 256, 16384, 16384, 3, "bgm bus restored");

    // Bus mute via SoundClass name ("SC_BGM" -> BGM bus).
    appliedBefore = session.serviceStats().commandsApplied;
    CHECK(session.setSoundClassMuted("SC_BGM", true) != kInvalidAudioRequestId);
    CHECK(pumpUntil(session,
                    [&] { return session.serviceStats().commandsApplied > appliedBefore; }, 32));
    block = captureFreshBlocks(session, 1, kStaleBlocks);
    CHECK(allZero(block));
    appliedBefore = session.serviceStats().commandsApplied;
    CHECK(session.setSoundClassMuted("SC_BGM", false) != kInvalidAudioRequestId);
    CHECK(pumpUntil(session,
                    [&] { return session.serviceStats().commandsApplied > appliedBefore; }, 32));
    block = captureFreshBlocks(session, 1, kStaleBlocks);
    checkBlockLevel(block, 256, 16384, 16384, 3, "soundclass unmuted");

    // SoundClass gain 0.25 -> 4096.
    appliedBefore = session.serviceStats().commandsApplied;
    CHECK(session.setSoundClassGain("SC_BGM", 0.25f) != kInvalidAudioRequestId);
    CHECK(pumpUntil(session,
                    [&] { return session.serviceStats().commandsApplied > appliedBefore; }, 32));
    block = captureFreshBlocks(session, 1, kStaleBlocks);
    checkBlockLevel(block, 256, 4096, 4096, 3, "soundclass gain 0.25");
    appliedBefore = session.serviceStats().commandsApplied;
    CHECK(session.setSoundClassGain("SC_BGM", 1.0f) != kInvalidAudioRequestId);
    CHECK(pumpUntil(session,
                    [&] { return session.serviceStats().commandsApplied > appliedBefore; }, 32));
    block = captureFreshBlocks(session, 1, kStaleBlocks);
    checkBlockLevel(block, 256, 16384, 16384, 3, "soundclass gain restored");

    // Manifest duck rule voice_active -> BGM 0.5 is automatic: the controller
    // rejects manual activation of an automatic trigger, and ducks BGM while
    // a primary voice is active.
    appliedBefore = session.serviceStats().commandsApplied;
    CHECK(session.setDuckTriggerActive("voice_active", true) != kInvalidAudioRequestId);
    CHECK(pumpUntil(session,
                    [&] { return session.serviceStats().commandsApplied > appliedBefore; }, 32));
    CHECK_NEAR(session.serviceStats().bgmDuckFactor, 1.0, 1e-6);
    // Drain and check the command result: automatic trigger activation fails.
    {
      bool sawRejected = false;
      AudioCommandResult r{};
      while (session.service().pollResult(r)) {
        if (r.kind == AudioCommandKind::SetDuckTriggerActive && !r.ok) sawRejected = true;
      }
      CHECK(sawRejected);
    }
    appliedBefore = session.serviceStats().commandsApplied;
    CHECK(session.playVoice("voice/Line", fade0) != kInvalidAudioRequestId);
    CHECK(pumpUntil(session,
                    [&] {
                      return session.serviceStats().commandsApplied > appliedBefore &&
                             session.serviceStats().activeVoice >= 1 &&
                             session.serviceStats().bgmDuckFactor < 0.75f;
                    },
                    32));
    CHECK_NEAR(session.serviceStats().bgmDuckFactor, 0.5, 0.01);
    appliedBefore = session.serviceStats().commandsApplied;
    CHECK(session.stopAllVoices() != kInvalidAudioRequestId);
    CHECK(pumpUntil(session,
                    [&] {
                      return session.serviceStats().commandsApplied > appliedBefore &&
                             session.serviceStats().activeVoice == 0 &&
                             session.serviceStats().bgmDuckFactor > 0.99f;
                    },
                    32));
    block = captureFreshBlocks(session, 1, kStaleBlocks);
    checkBlockLevel(block, 256, 16384, 16384, 3, "bgm unducked");

    // Custom manual duck trigger id + clear (exact 0.25 gain).
    appliedBefore = session.serviceStats().commandsApplied;
    CHECK(session.setDuckTrigger("custom_bgm_duck", BusId::BGM, 0.25f, 10, 0.0f, 0.0f) !=
          kInvalidAudioRequestId);
    CHECK(session.setDuckTriggerActive("custom_bgm_duck", true) != kInvalidAudioRequestId);
    CHECK(pumpUntil(session,
                    [&] {
                      return session.serviceStats().commandsApplied >= appliedBefore + 2 &&
                             session.serviceStats().bgmDuckFactor < 0.5f;
                    },
                    32));
    CHECK_NEAR(session.serviceStats().bgmDuckFactor, 0.25, 0.01);
    block = captureFreshBlocks(session, 1, kStaleBlocks);
    checkBlockLevel(block, 256, 4096, 4096, 3, "bgm custom duck 0.25");
    appliedBefore = session.serviceStats().commandsApplied;
    CHECK(session.clearDuckTrigger("custom_bgm_duck") != kInvalidAudioRequestId);
    CHECK(pumpUntil(session,
                    [&] {
                      return session.serviceStats().commandsApplied > appliedBefore &&
                             session.serviceStats().bgmDuckFactor > 0.99f;
                    },
                    32));
    block = captureFreshBlocks(session, 1, kStaleBlocks);
    checkBlockLevel(block, 256, 16384, 16384, 3, "bgm custom duck cleared");

    // Immediate runtime software mute: exact-zero S16 output while the mix
    // and runtime frame counters keep advancing.
    const uint64_t framesBeforeMute = session.runtimeTelemetry().framesRendered;
    session.setMuted(true);
    CHECK(session.muted());
    // Up to 4 queued old blocks + 1 in-flight block: discard 6 to guarantee
    // fresh muted blocks, then capture 2.
    block = captureFreshBlocks(session, 2, 6);
    CHECK_EQ_INT(block.size(), 512 * 2);
    CHECK(allZero(block));
    const Ps4AudioTelemetry mutedTel = session.runtimeTelemetry();
    CHECK(mutedTel.muted);
    CHECK(mutedTel.framesRendered > framesBeforeMute);
    CHECK(mutedTel.framesSubmitted > framesBeforeMute);
    const AudioDeviceMarker mutedMarker = session.makeDeviceMarker();
    CHECK(mutedMarker.muted);
    CHECK(audioDeviceMarkerPassed(mutedMarker));
    session.setMuted(false);
    CHECK(!session.muted());
    block = captureFreshBlocks(session, 1, 6);
    checkBlockLevel(block, 256, 16384, 16384, 3, "bgm after unmute");

    // stopAll enqueues BGM + SE + Voice stop commands.
    appliedBefore = session.serviceStats().commandsApplied;
    CHECK_EQ_INT(session.stopAll(0.0f), 3);
    CHECK(pumpUntil(session,
                    [&] {
                      return session.serviceStats().commandsApplied >= appliedBefore + 3 &&
                             session.serviceStats().activeBgm == 0;
                    },
                    42));
    const AudioServiceStats stopped = session.serviceStats();
    CHECK_EQ_INT(stopped.activeBgm, 0);
    CHECK_EQ_INT(stopped.activeSe, 0);
    CHECK_EQ_INT(stopped.activeVoice, 0);
    block = captureFreshBlocks(session, 1, 5);
    CHECK(allZero(block));

    // Stop, close, then re-open + re-start on the same session (observer hook
    // re-bound, clock reset).
    session.stop();
    CHECK(!session.isRunning());
    session.close();
    CHECK(!session.isOpen());
    CHECK(session.open(&err));
    CHECK(session.start(&err));
    CHECK(session.isRunning());
    CHECK(pumpUntil(session, [&] { return session.runtimeTelemetry().framesRendered >= 256; }, 32));
    const AudioDeviceMarker reopened = session.makeDeviceMarker();
    CHECK(audioDeviceMarkerPassed(reopened));
    // AudioService counters are cumulative for the service lifetime (BGM +
    // voice play in this block = 2 requests / 2 ok) and survive runtime
    // stop/close/re-open; shutdown()+init() builds a fresh service.
    CHECK_EQ_INT(reopened.playRequests, 2);
    CHECK_EQ_INT(reopened.playOk, 2);
    session.stop();
    session.close();
    session.shutdown();
    CHECK(!session.isInitialized());
  }
}

// ---------------------------------------------------------------------------
// Suite 6: A/V sync transport (pause / resume / seek / bridge)
// ---------------------------------------------------------------------------

void suiteTransportClock() {
  auto registry = mountFixtureRegistry();
  Ps4AudioSession session(fixtureConfig(registry.get(), 256));
  CHECK(session.init(nullptr));
  std::string err;
  CHECK(session.open(&err));
  CHECK(session.start(&err));
  CHECK(session.isRunning());
  CHECK(session.videoClock() == &session.videoClockBridge());
  CHECK(session.videoClockBridge().enabled());
  CHECK(session.videoClockBridge().available());
  CHECK(session.videoClockBridge().isPlaying());

  const auto playOptions = [] {
    PlayOptions o;
    o.fadeInMs = 0.0f;
    return o;
  }();
  const AudioRequestId bgmReq = session.playBgm("SC_LoopBgm", playOptions);
  CHECK(bgmReq != kInvalidAudioRequestId);

  // Advance the runtime and master clock. Snapshot by value: updateClock()
  // returns a reference to the clock's internal snapshot, which subsequent
  // updates mutate in place.
  CHECK(session.waitForRenderedFrames(256 * 4, 5000));
  const dg::avsync::ClockSnapshot snap1 = session.updateClock();
  CHECK(snap1.running);
  CHECK(snap1.audioAvailable);
  CHECK(snap1.master == dg::avsync::ClockMaster::AudioSamples);
  CHECK(session.masterClock().audioLocked());
  CHECK(snap1.totalRenderedFrames >= 256 * 4);
  CHECK_NEAR(snap1.audioSeconds,
             static_cast<double>(snap1.totalRenderedFrames) / 48000.0, 1e-9);
  CHECK(snap1.presentationSeconds > 0.0);
  CHECK(snap1.presentationSeconds >= snap1.audioSeconds - 1e-6);
  CHECK_NEAR(session.videoClock()->mediaTimeSeconds(), snap1.presentationSeconds, 1e-12);
  CHECK(session.videoClock()->isPlaying());
  CHECK(session.videoClock()->available());
  CHECK_EQ_INT(session.runtimeClockState().sampleRate, 48000);

  // Pause: audio thread stops calling the observer, clock freezes.
  CHECK(session.setPaused(true, &err));
  CHECK(err.empty());
  CHECK(session.isPaused());
  CHECK_EQ_INT(session.runtimeTelemetry().pauses, 1);
  CHECK(!session.runtimeClockState().playing);
  CHECK(!session.masterClock().isRunning());
  CHECK(!session.videoClock()->isPlaying());
  const double pausedPresentation = session.updateClock().presentationSeconds;
  CHECK(!session.updateClock().running);
  const double pausedAgain = session.updateClock().presentationSeconds;
  CHECK_NEAR(pausedAgain, pausedPresentation, 0.0);
  CHECK_NEAR(session.masterClock().presentationTimeSeconds(), pausedPresentation, 0.0);
  // Paused blocks still flow (silence) and can be pumped.
  const uint64_t pausedBlocksBefore = session.runtimeTelemetry().pausedBlocks;
  CHECK(pumpUntil(session,
                  [&] {
                    return session.runtimeTelemetry().pausedBlocks >= pausedBlocksBefore + 2;
                  },
                  32));
  CHECK(session.runtimeTelemetry().pausedBlocks >= pausedBlocksBefore + 2);
  // Idempotent pause.
  CHECK(session.setPaused(true, &err));
  CHECK_EQ_INT(session.runtimeTelemetry().pauses, 1);

  // Resume: observer advances the clock again.
  const uint64_t framesAtPause = session.runtimeTelemetry().framesRendered;
  CHECK(session.setPaused(false, &err));
  CHECK(err.empty());
  CHECK(!session.isPaused());
  CHECK_EQ_INT(session.runtimeTelemetry().resumes, 1);
  CHECK(session.runtimeClockState().playing);
  CHECK(session.videoClock()->isPlaying());
  CHECK(session.waitForRenderedFrames(framesAtPause + 512, 5000));
  const dg::avsync::ClockSnapshot snap2 = session.updateClock();
  CHECK(snap2.running);
  CHECK(snap2.master == dg::avsync::ClockMaster::AudioSamples);
  CHECK(snap2.audioSeconds > snap1.audioSeconds);
  CHECK(snap2.presentationSeconds > pausedPresentation);
  // Idempotent resume.
  CHECK(session.setPaused(false, &err));
  CHECK_EQ_INT(session.runtimeTelemetry().resumes, 1);

  // Seek while playing: quiesces, resets both clocks, resumes.
  const uint64_t rendersBeforeSeek = session.runtimeTelemetry().framesRendered;
  CHECK(session.seek(2.5, &err));
  CHECK(err.empty());
  CHECK(!session.isPaused());
  CHECK(session.runtimeClockState().playing);
  const Ps4AudioTelemetry afterSeek = session.runtimeTelemetry();
  CHECK_EQ_INT(afterSeek.seeks, 1);
  CHECK(afterSeek.mediaTimeSeconds >= 2.5);
  CHECK(afterSeek.mediaTimeSeconds < 2.7);
  CHECK(session.masterClock().stats().seeks >= 1);
  CHECK(session.runtimeTelemetry().framesRendered > rendersBeforeSeek);
  CHECK(session.waitForRenderedFrames(afterSeek.framesRendered + 512, 5000));
  const dg::avsync::ClockSnapshot snap3 = session.updateClock();
  CHECK(snap3.running);
  CHECK(snap3.master == dg::avsync::ClockMaster::AudioSamples);
  CHECK(snap3.audioSeconds >= 2.5);
  CHECK(snap3.audioSeconds < 2.8);
  CHECK(snap3.presentationSeconds >= 2.5);
  CHECK(snap3.presentationSeconds < 2.8);

  // Seek while paused: stays paused, paused snapshot anchors at the new time.
  CHECK(session.setPaused(true, &err));
  CHECK(session.seek(5.0, &err));
  CHECK(err.empty());
  CHECK(session.isPaused());
  CHECK(!session.runtimeClockState().playing);
  CHECK_EQ_INT(session.runtimeTelemetry().seeks, 2);
  const dg::avsync::ClockSnapshot pausedSnap = session.updateClock();
  CHECK(!pausedSnap.running);
  CHECK_NEAR(pausedSnap.presentationSeconds, 5.0, 1e-9);
  CHECK_NEAR(pausedSnap.audioSeconds, 5.0, 1e-9);
  // Resume from the paused seek position.
  CHECK(session.setPaused(false, &err));
  CHECK(session.waitForRenderedFrames(session.runtimeTelemetry().framesRendered + 256, 5000));
  const dg::avsync::ClockSnapshot snap5 = session.updateClock();
  CHECK(snap5.running);
  CHECK(snap5.presentationSeconds >= 5.0);
  CHECK(snap5.presentationSeconds < 5.3);

  // Invalid seeks are rejected and leave the session running.
  CHECK(!session.seek(std::numeric_limits<double>::quiet_NaN(), &err));
  CHECK(err.find("finite") != std::string::npos);
  CHECK(!session.seek(-1.0, &err));
  CHECK(err.find("finite") != std::string::npos);
  CHECK(!session.seek(std::numeric_limits<double>::infinity(), &err));
  CHECK(session.isRunning());
  CHECK(session.runtimeClockState().playing);

  // Marker carries clock + sync fields.
  const AudioDeviceMarker marker = session.makeDeviceMarker();
  CHECK(audioDeviceMarkerPassed(marker));
  CHECK(marker.clockMaster == "audio-samples");
  CHECK(marker.clockLocked);
  CHECK(marker.clockSeconds >= 5.0);
  CHECK(marker.clockAudioSeconds >= 5.0);
  CHECK_EQ_INT(marker.seeks, 2);
  // Runtime pause/resume counters include the quiesce pairs issued by seek()
  // while playing (one at the first seek) plus the explicit pause/resume
  // around the mid-test seek: pauses = 1 + 1 + 1 = 3, resumes = 1 + 1 + 1 = 3.
  CHECK_EQ_INT(marker.pauses, 3);
  CHECK_EQ_INT(marker.resumes, 3);
  const std::string line = formatAudioDeviceMarker(marker);
  CHECK(line.find("seeks=2") != std::string::npos);
  CHECK(line.find("pauses=3") != std::string::npos);
  CHECK(line.find("resumes=3") != std::string::npos);
  CHECK(line.find("clockLocked=true") != std::string::npos);

  session.stop();
  session.close();
  session.shutdown();

  // ---- startPaused runtime config: session starts paused and resumes
  {
    auto reg2 = mountFixtureRegistry();
    Ps4AudioSessionConfig cfg = fixtureConfig(reg2.get(), 256);
    cfg.runtime.startPaused = true;
    Ps4AudioSession pausedSession(std::move(cfg));
    CHECK(pausedSession.init(nullptr));
    CHECK(pausedSession.isPaused());
    CHECK(pausedSession.open(&err));
    CHECK(pausedSession.isPaused());
    CHECK(pausedSession.start(&err));
    CHECK(pausedSession.isRunning());
    CHECK(pausedSession.isPaused());
    CHECK(!pausedSession.masterClock().isRunning());
    CHECK_EQ_INT(pausedSession.runtimeClockState().mediaTimeSeconds, 0.0);
    CHECK(pausedSession.waitForRenderedFrames(1, 50) == false); // paused: no media frames
    const Ps4AudioTelemetry t = pausedSession.runtimeTelemetry();
    CHECK(t.running);
    CHECK(t.paused);
    CHECK(t.callbacks == 0);
    CHECK(t.pausedBlocks > 0 || t.framesSubmitted > 0);
    const AudioDeviceMarker pausedMarker = pausedSession.makeDeviceMarker();
    CHECK(pausedMarker.open);
    CHECK(pausedMarker.running);
    CHECK(audioDeviceMarkerPassed(pausedMarker));
    CHECK(!pausedMarker.clockLocked);
    CHECK(pausedMarker.clockMaster == "paused");
    CHECK(pausedSession.setPaused(false, &err));
    CHECK(!pausedSession.isPaused());
    CHECK(pausedSession.waitForRenderedFrames(256, 5000));
    CHECK(pausedSession.masterClock().isRunning());
    pausedSession.stop();
    pausedSession.close();
    pausedSession.shutdown();
  }
}

} // namespace

int main(int argc, char** argv) {
  for (int i = 1; i < argc; ++i) {
    const std::string arg = argv[i];
    if (arg == "--fixture-dir" && i + 1 < argc) {
      gFixtureDir = argv[++i];
    } else if (arg == "--help" || arg == "-h") {
      std::cout << "usage: dg_audio_session_tests [--fixture-dir DIR]\n";
      return 0;
    } else {
      std::cout << "unknown argument: " << arg << "\n";
      return 2;
    }
  }
  std::cout << "dg_audio_session_tests fixture_dir=" << gFixtureDir << "\n";
  if (!std::filesystem::exists(fixturePath("audio_cue_manifest.json"))) {
    std::cout << "FATAL: fixture missing at " << gFixtureDir << "\n";
    return 1;
  }

  struct Suite {
    const char* name;
    void (*fn)();
  };
  const Suite suites[] = {
      {"markers", suiteMarkers},
      {"lifecycle", suiteLifecycle},
      {"cue_expansion_and_sequence", suiteCueExpansionAndSequence},
      {"real_manifest", suiteRealManifest},
      {"device_path", suiteDevicePath},
      {"transport_clock", suiteTransportClock},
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
