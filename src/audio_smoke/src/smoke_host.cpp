// Host runner for the PS4 AudioOut smoke (task p64).
//
// Drives the full production runtime path on the host:
//   CueController + WavAssetProvider (real staged WAVs, or the deterministic
//   synthetic provider in --selftest/metadata-only mode) -> Ps4AudioRuntime
//   audio thread -> blocking FakePs4AudioOutDevice -> consumer thread that
//   captures the exact S16 stereo blocks submitted to the device.
//
// The first 140 blocks (143,360 frames) are hashed with FNV-1a over the S16LE
// device bytes and compared bit-for-bit with a fresh direct
// CueController::renderFloat + convertFloatToPcm16 reference pass. After the
// hash window the runner exercises output gain, BGM bus mute/unmute, pause /
// clock freeze / resume, seek, hardware volume, software mute, StopAllVoices
// and orderly drain/close, checking captured-block properties and telemetry.

#include "dg/audio_smoke/smoke_scenario.hpp"

#include "smoke_internal.hpp"

#include "dg/audio/audio_types.hpp"
#include "dg/audio/cue_controller.hpp"
#include "dg/audio/cue_manifest.hpp"
#include "dg/audio/ps4_audio_out_backend.hpp"
#include "dg/audio/ps4_audio_runtime.hpp"
#include "dg/audio/wav_io.hpp"

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <filesystem>
#include <limits>
#include <memory>
#include <mutex>
#include <string>
#include <thread>
#include <utility>
#include <vector>

#if defined(__ORBIS__)
#error "smoke_host.cpp is host-only; build src/smoke_ps4.cpp for the PS4 target"
#endif

namespace dg::audio::smoke {

namespace {

// Post-hash block classification thresholds. Measured on the real staged WAVs
// (BGM bgm150_2 at 0.8 + ClickButton loop at 0.7): every mixed block peaks at
// >= 2404 int16, while the SE-only loop has quiet blocks with peak <= 64 in
// every 12-block loop period (max 9 non-quiet blocks in a row). BGM-only blocks
// peak at >= 2405. The synthetic provider is built with the same separation
// (BGM tone >= 9174, SE loop has 4,000-sample silence segments every 12,000).
constexpr int32_t kQuietPeakThreshold = 64;
constexpr int32_t kLoudPeakThreshold = 1500;
constexpr uint64_t kExpectedCommandCount = 6;  // mute, unmute, pause, resume, seek, stop-all
constexpr uint64_t kExpectedStopSilentRun = 40;  // 400 ms BGM crossfade = 19 blocks, then quiet

using SteadyClock = std::chrono::steady_clock;

template <typename Pred>
bool waitUntil(Pred predicate, uint32_t timeoutMs) {
  const auto deadline = SteadyClock::now() + std::chrono::milliseconds(timeoutMs);
  for (;;) {
    if (predicate()) {
      return true;
    }
    if (SteadyClock::now() >= deadline) {
      return false;
    }
    std::this_thread::sleep_for(std::chrono::milliseconds(1));
  }
}

std::string kv(const char* key, long long value) {
  return std::string(key) + "=" + std::to_string(value);
}

std::string kvU(const char* key, uint64_t value) {
  return std::string(key) + "=" + std::to_string(static_cast<unsigned long long>(value));
}

std::string kvD(const char* key, double value) {
  char buffer[64];
  std::snprintf(buffer, sizeof(buffer), "%s=%.6f", key, value);
  return std::string(buffer);
}

std::string kvF(const char* key, float value) {
  char buffer[64];
  std::snprintf(buffer, sizeof(buffer), "%s=%.6f", key, static_cast<double>(value));
  return std::string(buffer);
}

struct ConsumerSnapshot {
  uint64_t blocksCaptured = 0;
  uint64_t framesCaptured = 0;
  uint64_t shortReads = 0;
  uint64_t hashBlocks = 0;
  uint64_t hashFrames = 0;
  uint64_t hashValue = 0;
  uint64_t hashWindowSilent = 0;
  int32_t hashWindowMinPeak = 0;
  int32_t hashWindowMaxPeak = 0;
  uint64_t silentTotal = 0;
  uint64_t nonzeroTotal = 0;
  uint64_t quietTotal = 0;
  uint64_t loudTotal = 0;
  uint64_t currentSilentRun = 0;
  uint64_t currentNonSilentRun = 0;
  uint64_t currentQuietRun = 0;
  uint64_t currentLoudRun = 0;
  int32_t lastPeak = 0;
};

// Consumer thread modelling the device playback cadence: waits for queued
// blocks on the blocking fake device, pops exactly one 1024-frame S16 stereo
// block at a time and records hash-window PCM + block statistics.
class HostConsumer {
 public:
  HostConsumer(FakePs4AudioOutDevice& fake, size_t blockFrames)
      : fake_(fake), blockFrames_(blockFrames) {}

  ~HostConsumer() {
    requestStop();
    join();
  }

  HostConsumer(const HostConsumer&) = delete;
  HostConsumer& operator=(const HostConsumer&) = delete;

  void start() {
    if (!thread_.joinable()) {
      thread_ = std::thread(&HostConsumer::run, this);
    }
  }

  void requestStop() noexcept { stop_.store(true, std::memory_order_release); }
  void hold() noexcept { hold_.store(true, std::memory_order_release); }

  void join() {
    if (thread_.joinable()) {
      thread_.join();
    }
  }

  ConsumerSnapshot snapshot() const {
    std::lock_guard<std::mutex> lock(mutex_);
    return snap_;
  }

  std::vector<int16_t> captureCopy() const {
    std::lock_guard<std::mutex> lock(mutex_);
    return capture_;
  }

 private:
  void run() {
    std::vector<int16_t> buffer(blockFrames_ * 2);
    while (!stop_.load(std::memory_order_acquire)) {
      if (hold_.load(std::memory_order_acquire)) {
        std::this_thread::sleep_for(std::chrono::milliseconds(1));
        continue;
      }
      if (!fake_.waitForQueuedBlocks(1, 5)) {
        continue;
      }
      const size_t got = fake_.consumeFrames(buffer.data(), blockFrames_);
      if (got == 0) {
        continue;
      }
      const size_t samples = got * 2;
      int32_t peak = 0;
      for (size_t i = 0; i < samples; ++i) {
        const int32_t sample = static_cast<int32_t>(buffer[i]);
        const int32_t magnitude = sample < 0 ? -sample : sample;
        if (magnitude > peak) {
          peak = magnitude;
        }
      }

      std::lock_guard<std::mutex> lock(mutex_);
      ++snap_.blocksCaptured;
      snap_.framesCaptured += got;
      if (got != blockFrames_) {
        ++snap_.shortReads;
      }
      if (snap_.blocksCaptured <= kHashWindowBlocks && got == blockFrames_) {
        if (snap_.hashBlocks == 0 || peak < snap_.hashWindowMinPeak) {
          snap_.hashWindowMinPeak = peak;
        }
        if (peak > snap_.hashWindowMaxPeak) {
          snap_.hashWindowMaxPeak = peak;
        }
        if (peak == 0) {
          ++snap_.hashWindowSilent;
        }
        hash_.updateS16Stereo(buffer.data(), samples);
        ++snap_.hashBlocks;
        snap_.hashFrames += got;
        snap_.hashValue = hash_.value();
        capture_.insert(capture_.end(), buffer.begin(),
                        buffer.begin() + static_cast<std::ptrdiff_t>(samples));
      }

      const bool silent = peak == 0;
      const bool quiet = peak <= kQuietPeakThreshold;
      const bool loud = peak >= kLoudPeakThreshold;
      if (silent) {
        ++snap_.silentTotal;
        ++snap_.currentSilentRun;
        snap_.currentNonSilentRun = 0;
      } else {
        snap_.currentSilentRun = 0;
        ++snap_.nonzeroTotal;
        ++snap_.currentNonSilentRun;
      }
      if (quiet) {
        ++snap_.quietTotal;
        ++snap_.currentQuietRun;
      } else {
        snap_.currentQuietRun = 0;
      }
      if (loud) {
        ++snap_.loudTotal;
        ++snap_.currentLoudRun;
      } else {
        snap_.currentLoudRun = 0;
      }
      snap_.lastPeak = peak;
    }
  }

  FakePs4AudioOutDevice& fake_;
  size_t blockFrames_ = 0;
  std::atomic<bool> stop_{false};
  std::atomic<bool> hold_{false};
  mutable std::mutex mutex_;
  ConsumerSnapshot snap_;
  Fnv1a64 hash_;
  std::vector<int16_t> capture_;
  std::thread thread_;
};

struct EventSummary {
  uint64_t bgmStarted = 0;
  uint64_t bgmFinished = 0;
  uint64_t bgmStopped = 0;
  uint64_t seStarted = 0;
  uint64_t seFinished = 0;
  uint64_t seStopped = 0;
  uint64_t seStolen = 0;
  uint64_t voiceStarted = 0;
  uint64_t voiceQueued = 0;
  uint64_t voiceFinished = 0;
  uint64_t voiceStopped = 0;
  uint64_t voiceRejected = 0;
  uint64_t total = 0;

  uint64_t primaryStartedFrame = 0;
  uint64_t primaryFinishedFrame = 0;
  uint64_t queuedStartedFrame = 0;
  uint64_t queuedFinishedFrame = 0;
  uint64_t queuedEventFrame = 0;
  bool primaryStartedSeen = false;
  bool primaryFinishedSeen = false;
  bool queuedStartedSeen = false;
  bool queuedFinishedSeen = false;
  bool queuedEventSeen = false;
};

EventSummary summarizeEvents(const std::vector<CueEvent>& events) {
  EventSummary out;
  for (const CueEvent& event : events) {
    ++out.total;
    switch (event.type) {
      case CueEventType::BgmStarted:
        ++out.bgmStarted;
        break;
      case CueEventType::BgmFinished:
        ++out.bgmFinished;
        break;
      case CueEventType::BgmStopped:
        ++out.bgmStopped;
        break;
      case CueEventType::SeStarted:
        ++out.seStarted;
        break;
      case CueEventType::SeFinished:
        ++out.seFinished;
        break;
      case CueEventType::SeStopped:
        ++out.seStopped;
        break;
      case CueEventType::SeStolen:
        ++out.seStolen;
        break;
      case CueEventType::VoiceStarted:
        ++out.voiceStarted;
        if (event.assetId == kSmokeVoicePrimaryAsset) {
          out.primaryStartedSeen = true;
          out.primaryStartedFrame = event.frame;
        } else if (event.assetId == kSmokeVoiceQueuedAsset) {
          out.queuedStartedSeen = true;
          out.queuedStartedFrame = event.frame;
        }
        break;
      case CueEventType::VoiceQueued:
        ++out.voiceQueued;
        if (event.assetId == kSmokeVoiceQueuedAsset) {
          out.queuedEventSeen = true;
          out.queuedEventFrame = event.frame;
        }
        break;
      case CueEventType::VoiceFinished:
        ++out.voiceFinished;
        if (event.assetId == kSmokeVoicePrimaryAsset) {
          out.primaryFinishedSeen = true;
          out.primaryFinishedFrame = event.frame;
        } else if (event.assetId == kSmokeVoiceQueuedAsset) {
          out.queuedFinishedSeen = true;
          out.queuedFinishedFrame = event.frame;
        }
        break;
      case CueEventType::VoiceStopped:
        ++out.voiceStopped;
        break;
      case CueEventType::VoiceRejected:
        ++out.voiceRejected;
        break;
    }
  }
  return out;
}

}  // namespace

HostSmokeResult runHostSmoke(const HostSmokeOptions& options, std::FILE* log) {
  HostSmokeResult result;
  internal::CheckLog chk;
  chk.log = log;
  const bool synthetic = options.synthetic;
  result.realAssets = !synthetic;

  const auto failEarly = [&](const std::string& why) {
    result.ok = false;
    result.checksPassed = chk.passed;
    result.checksFailed = chk.failed;
    result.failure = why;
    if (log != nullptr) {
      std::fprintf(log, "audio_smoke: checks_passed=%d checks_failed=%d\n", chk.passed,
                   chk.failed);
      std::fprintf(log, "audio_smoke: result=FAIL\n");
      std::fflush(log);
    }
    return result;
  };

  if (log != nullptr) {
    std::fprintf(log, "audio_smoke: mode=host assets=%s synthetic=%d\n",
                 synthetic ? "synthetic" : "real", synthetic ? 1 : 0);
    std::fprintf(log, "audio_smoke: manifest_path=%s assets_dir=%s\n",
                 options.paths.manifestPath.c_str(), options.paths.assetsDir.c_str());
  }

  // ---- Cue manifest contract ------------------------------------------------
  CueManifest manifest;
  std::string err;
  const bool manifestLoaded = manifest.loadFromFile(options.paths.manifestPath, &err);
  chk.check("manifest_loaded", manifestLoaded, manifestLoaded ? std::string() : err);
  if (!manifestLoaded) {
    return failEarly("manifest_loaded: " + err);
  }
  {
    const CueManifestSummary& s = manifest.summary();
    const MixConfig& mix = manifest.mix();
    if (log != nullptr) {
      std::fprintf(log,
                   "audio_smoke: manifest waves=%llu cues=%llu sc=%llu cs=%llu sample_rate=%u "
                   "channels=%u quantum_frames=%u bgm_fade_in_ms=%.1f bgm_crossfade_ms=%.1f\n",
                   static_cast<unsigned long long>(s.waves),
                   static_cast<unsigned long long>(s.totalCues),
                   static_cast<unsigned long long>(s.scCues),
                   static_cast<unsigned long long>(s.csCues), mix.sampleRate, mix.channels,
                   mix.fadeQuantumFrames, static_cast<double>(mix.bgmFadeInMs),
                   static_cast<double>(mix.bgmCrossfadeMs));
    }
  }
  std::string manifestErr;
  const bool manifestOk = checkSmokeManifest(manifest, &manifestErr);
  chk.check("manifest_contract", manifestOk, manifestErr);
  if (!manifestOk && log != nullptr) {
    std::fprintf(log, "audio_smoke: manifest_contract_detail=%s\n", manifestErr.c_str());
  }

  // ---- Provider + staged asset table ---------------------------------------
  SmokeAssetTable table;
  std::unique_ptr<WavAssetProvider> wavProvider;
  std::unique_ptr<internal::SyntheticAssetProvider> syntheticProvider;
  CueAssetProvider* provider = nullptr;
  if (synthetic) {
    syntheticProvider = std::make_unique<internal::SyntheticAssetProvider>();
    provider = syntheticProvider.get();
    if (options.checkTableIfPresent) {
      const std::string tsvPath = joinAssetPath(options.paths.assetsDir, "audio_smoke_assets.tsv");
      std::FILE* tsvFile = std::fopen(tsvPath.c_str(), "rb");
      const bool tsvPresent = tsvFile != nullptr;
      if (tsvFile != nullptr) {
        std::fclose(tsvFile);
      }
      if (tsvPresent) {
        std::string tableErr;
        const bool tableLoaded = table.loadFromTsv(tsvPath, &tableErr);
        chk.check("asset_table_loaded", tableLoaded, tableLoaded ? std::string() : tableErr);
        if (!tableLoaded) {
          return failEarly("asset_table_loaded: " + tableErr);
        }
        std::string contractErr;
        const bool tableOk = checkSmokeAssetTable(table, &contractErr);
        chk.check("asset_table_contract", tableOk, contractErr);
        if (!tableOk) {
          return failEarly("asset_table_contract: " + contractErr);
        }
        if (log != nullptr) {
          std::fprintf(log,
                       "audio_smoke: assets_mode=metadata-only real_assets=absent tsv=%s "
                       "records=%zu total_frames=%llu total_bytes=%llu\n",
                       tsvPath.c_str(), table.size(),
                       static_cast<unsigned long long>(kExpectedValidatedFrames),
                       static_cast<unsigned long long>(11993804ULL));
        }
      } else if (log != nullptr) {
        std::fprintf(log,
                     "audio_smoke: assets_mode=metadata-only real_assets=absent tsv=absent\n");
      }
    } else if (log != nullptr) {
      std::fprintf(log, "audio_smoke: assets_mode=synthetic real_assets=absent\n");
    }
  } else {
    std::string tableErr;
    const std::string tsvPath = joinAssetPath(options.paths.assetsDir, "audio_smoke_assets.tsv");
    const bool tableLoaded = table.loadFromTsv(tsvPath, &tableErr);
    chk.check("asset_table_loaded", tableLoaded, tableLoaded ? std::string() : tableErr);
    if (!tableLoaded) {
      return failEarly("asset_table_loaded: " + tableErr);
    }
    std::string contractErr;
    const bool tableOk = checkSmokeAssetTable(table, &contractErr);
    chk.check("asset_table_contract", tableOk, contractErr);
    std::string availDetail;
    const bool avail = smokeRealAssetsAvailable(options.paths, &availDetail);
    chk.check("real_assets_available", avail, avail ? std::string() : availDetail);
    if (!avail) {
      return failEarly("real_assets_available: " + availDetail);
    }
    wavProvider =
        std::make_unique<WavAssetProvider>(table, joinAssetPath(options.paths.assetsDir, "wav"));
    provider = wavProvider.get();
    if (log != nullptr) {
      std::fprintf(log, "audio_smoke: assets_mode=full real_assets=present tsv=%s\n", tsvPath.c_str());
      std::fprintf(log,
                   "audio_smoke: asset_table records=%zu total_frames=%llu total_bytes=%llu\n",
                   table.size(), static_cast<unsigned long long>(kExpectedValidatedFrames),
                   static_cast<unsigned long long>(11993804ULL));
    }
  }

  // ---- Deterministic pre-start scenario ------------------------------------
  CueController controller(manifest, provider);
  chk.check("controller_loaded", controller.isLoaded());
  if (!controller.isLoaded()) {
    return failEarly("controller_loaded");
  }
  chk.check("controller_format",
            controller.sampleRate() == kSmokeSampleRate && controller.quantumFrames() == 64,
            kv("sample_rate", controller.sampleRate()) + " " + kv("quantum", controller.quantumFrames()));
  controller.setRandomSeed(0x6441ULL);
  ScenarioSetup setup;
  std::string setupErr;
  const bool setupOk = setupCueScenario(controller, &setup, &setupErr);
  chk.check("scenario_setup", setupOk, setupErr);
  chk.check("play_bgm", setup.bgmStarted);
  chk.check("play_se_loop", setup.seLoopStarted);
  chk.check("play_se_oneshot", setup.seOneShotStarted);
  chk.check("play_voice_primary", setup.voicePrimaryStarted);
  chk.check("play_voice_queued", setup.voiceQueuedStarted);
  if (!setupOk) {
    return failEarly("scenario_setup: " + setupErr);
  }
  if (log != nullptr) {
    std::fprintf(log,
                 "audio_smoke: scenario bgm=%s se_loop=%s se_oneshot=%s voice_primary=%s "
                 "voice_queued=%s seed=0x0000000000006441 bgm_volume=0.8 se_loop_volume=0.7 "
                 "se_oneshot_volume=0.9 voice_volume=1.0 bgm_fade_in_ms=50 bgm_fade_out_ms=100\n",
                 kSmokeBgmAsset, kSmokeSeLoopAsset, kSmokeSeOneShotAsset, kSmokeVoicePrimaryAsset,
                 kSmokeVoiceQueuedAsset);
    std::fprintf(log,
                 "audio_smoke: scenario_playback_ids bgm=%llu se_loop=%llu se_oneshot=%llu "
                 "voice_primary=%llu voice_queued=%llu\n",
                 static_cast<unsigned long long>(setup.bgmPlaybackId),
                 static_cast<unsigned long long>(setup.seLoopPlaybackId),
                 static_cast<unsigned long long>(setup.seOneShotPlaybackId),
                 static_cast<unsigned long long>(setup.voicePrimaryPlaybackId),
                 static_cast<unsigned long long>(setup.voiceQueuedPlaybackId));
  }
  {
    const BgmSlotStatus preBgm = controller.bgmStatus(BgmSlot::A);
    const CueControllerStats preStats = controller.stats();
    const bool preOk = (preBgm.state == BgmSlotState::FadingIn || preBgm.state == BgmSlotState::Playing) &&
                       preBgm.assetId == kSmokeBgmAsset && controller.activeSeCount() == 2 &&
                       controller.voicePrimaryActive() && controller.voiceQueued() &&
                       preStats.bgmStarted == 1 && preStats.seStarted == 2 &&
                       preStats.voiceStarted == 1 && preStats.voiceQueued == 1;
    chk.check("scenario_pre_start_state", preOk,
              std::string("bgm_state=") + bgmSlotStateName(preBgm.state) + " active_se=" +
                  std::to_string(controller.activeSeCount()) + " voice_primary=" +
                  std::to_string(controller.voicePrimaryActive() ? 1 : 0) + " voice_queued=" +
                  std::to_string(controller.voiceQueued() ? 1 : 0));
  }

  // ---- Direct-render reference hash ----------------------------------------
  uint64_t refHash = 0;
  uint64_t refFrames = 0;
  std::string refErr;
  const bool refOk = computeReferencePcmHash(options.paths, synthetic, &refHash, &refFrames, &refErr);
  chk.check("reference_hash_computed", refOk, refOk ? std::string() : refErr);
  chk.check("reference_frames_exact", refOk && refFrames == kHashWindowFrames,
            kvU("frames", refFrames));
  if (!refOk) {
    return failEarly("reference_hash_computed: " + refErr);
  }

  // ---- Runtime + blocking fake device + consumer thread --------------------
  Ps4AudioRuntimeConfig cfg;
  cfg.backend.portNo = 0;
  cfg.backend.blockFrames = kSmokeBlockFrames;
  cfg.backend.applyHardwareVolume = true;
  cfg.hostBlockingOutput = true;
  Ps4AudioRuntime runtime(cfg);
  std::string openErr;
  const bool opened = runtime.openWithController(
      AudioSpec{kSmokeSampleRate, kSmokeChannels}, &controller, &openErr);
  chk.check("runtime_open", opened, opened ? std::string() : openErr);
  if (!opened) {
    return failEarly("runtime_open: " + openErr);
  }
  {
    const Ps4AudioNegotiationResult neg = runtime.negotiation();
    const bool negOk = neg.match == Ps4AudioSpecMatch::Exact && neg.accepted &&
                       neg.requested.sampleRate == kSmokeSampleRate &&
                       neg.requested.channels == kSmokeChannels &&
                       neg.device.sampleRate == kSmokeSampleRate &&
                       neg.device.channels == kSmokeChannels && !neg.needsRateConversion &&
                       !neg.needsChannelConversion;
    chk.check("runtime_negotiation_exact", negOk, std::string("match=") + ps4AudioSpecMatchName(neg.match));
  }
  {
    const Ps4AudioTelemetry tOpen = runtime.telemetry();
    const bool tOk = tOpen.open && !tOpen.running && !tOpen.paused && !tOpen.muted &&
                     tOpen.blockFrames == kSmokeBlockFrames && tOpen.deviceHandle >= 1 &&
                     tOpen.sampleRate == kSmokeSampleRate && tOpen.channels == kSmokeChannels &&
                     tOpen.deviceErrors == 0 && tOpen.outputGain == 1.0f;
    chk.check("runtime_open_telemetry", tOk,
              std::string("open=") + (tOpen.open ? "1" : "0") + " running=" +
                  (tOpen.running ? "1" : "0") + " block_frames=" +
                  std::to_string(tOpen.blockFrames) + " handle=" + std::to_string(tOpen.deviceHandle));
  }
  SmokeClockProbe probe;
  probe.reset();
  runtime.setClockObserver(&SmokeClockProbe::bridge, &probe);

  HostConsumer consumer(runtime.backend().fakeDevice(), kSmokeBlockFrames);
  const bool started = runtime.start();
  chk.check("runtime_start", started && runtime.isRunning());
  if (!started) {
    runtime.close();
    return failEarly("runtime_start");
  }
  consumer.start();

  // ---- Hash window (first 140 blocks) --------------------------------------
  const bool captured140 = waitUntil(
      [&] { return consumer.snapshot().blocksCaptured >= kHashWindowBlocks; }, 5000);
  chk.check("hash_window_captured", captured140,
            kvU("captured_blocks", consumer.snapshot().blocksCaptured));
  const ConsumerSnapshot hashSnap = consumer.snapshot();
  result.pcmHash = hashSnap.hashValue;
  result.referenceHash = refHash;
  const bool hashMatch = hashSnap.hashBlocks == kHashWindowBlocks &&
                         hashSnap.hashFrames == kHashWindowFrames && hashSnap.hashValue == refHash;
  chk.check("hash_runtime_matches_reference", hashMatch,
            "runtime=" + internal::hex64(hashSnap.hashValue) + " reference=" +
                internal::hex64(refHash) + " hash_frames=" + std::to_string(hashSnap.hashFrames));
  chk.check("hash_window_frames", hashSnap.hashFrames == kHashWindowFrames && hashSnap.shortReads == 0,
            "hash_frames=" + std::to_string(hashSnap.hashFrames) + " short_reads=" +
                std::to_string(hashSnap.shortReads));
  chk.check("hash_window_blocks_nonzero",
            hashSnap.hashWindowSilent == 0 && hashSnap.hashWindowMinPeak > 0 &&
                hashSnap.hashWindowMaxPeak >= hashSnap.hashWindowMinPeak,
            "silent_blocks=" + std::to_string(hashSnap.hashWindowSilent) + " min_peak16=" +
                std::to_string(hashSnap.hashWindowMinPeak) + " max_peak16=" +
                std::to_string(hashSnap.hashWindowMaxPeak));
  if (log != nullptr) {
    std::fprintf(log,
                 "audio_smoke: hash_window blocks=%llu frames=%llu runtime_hash=%s reference_hash=%s match=%d\n",
                 static_cast<unsigned long long>(hashSnap.hashBlocks),
                 static_cast<unsigned long long>(hashSnap.hashFrames),
                 internal::hex64(hashSnap.hashValue).c_str(), internal::hex64(refHash).c_str(),
                 hashMatch ? 1 : 0);
    std::fprintf(log,
                 "audio_smoke: hash_window_stats silent_blocks=%llu min_peak16=%d max_peak16=%d\n",
                 static_cast<unsigned long long>(hashSnap.hashWindowSilent),
                 static_cast<int>(hashSnap.hashWindowMinPeak), static_cast<int>(hashSnap.hashWindowMaxPeak));
  }

  // ---- Software output gain (immediate atomics) ----------------------------
  {
    const uint64_t cbBefore = runtime.telemetry().callbacks;
    const bool setOk = runtime.setOutputGain(1.25f);
    chk.check("output_gain_set", setOk && runtime.outputGain() == 1.25f,
              kvF("output_gain", runtime.outputGain()));
    const bool nanRejected = runtime.setOutputGain(std::numeric_limits<float>::quiet_NaN());
    chk.check("output_gain_nan_rejected", !nanRejected && runtime.outputGain() == 1.25f,
              kvF("output_gain", runtime.outputGain()));
    const bool observed = waitUntil(
        [&] {
          const Ps4AudioTelemetry t = runtime.telemetry();
          return t.outputGain == 1.25f && !t.muted && t.callbacks >= cbBefore + 2;
        },
        3000);
    chk.check("output_gain_telemetry", observed, kvF("output_gain", runtime.telemetry().outputGain));
    const bool restored = runtime.setOutputGain(1.0f);
    chk.check("output_gain_restore", restored && runtime.outputGain() == 1.0f,
              kvF("output_gain", runtime.outputGain()));
  }

  // ---- BGM bus mute / unmute via command ring ------------------------------
  {
    uint64_t baseEnq = runtime.telemetry().commandsEnqueued;
    const bool enq = runtime.enqueueCommand(makeBusMutedCommand(BusId::BGM, true));
    chk.check("cmd_bus_mute_enqueued", enq);
    const bool applied =
        enq && waitUntil(
                  [&] {
                    const Ps4AudioTelemetry t = runtime.telemetry();
                    return t.commandsEnqueued == baseEnq + 1 &&
                           t.commandsApplied == t.commandsEnqueued && t.commandsPending == 0;
                  },
                  3000);
    chk.check("cmd_bus_mute_applied", applied);
    const ConsumerSnapshot fence = consumer.snapshot();
    const bool quietSeen = waitUntil(
        [&] { return consumer.snapshot().quietTotal >= fence.quietTotal + 1; }, 3000);
    const ConsumerSnapshot afterQuiet = consumer.snapshot();
    chk.check("bgm_mute_quiet_block_observed", quietSeen,
              "quiet_before=" + std::to_string(fence.quietTotal) + " quiet_after=" +
                  std::to_string(afterQuiet.quietTotal) + " last_peak16=" +
                  std::to_string(afterQuiet.lastPeak));

    baseEnq = runtime.telemetry().commandsEnqueued;
    const bool enq2 = runtime.enqueueCommand(makeBusMutedCommand(BusId::BGM, false));
    chk.check("cmd_bus_unmute_enqueued", enq2);
    const bool applied2 =
        enq2 && waitUntil(
                   [&] {
                     const Ps4AudioTelemetry t = runtime.telemetry();
                     return t.commandsEnqueued == baseEnq + 1 &&
                            t.commandsApplied == t.commandsEnqueued && t.commandsPending == 0;
                   },
                   3000);
    chk.check("cmd_bus_unmute_applied", applied2);
    const ConsumerSnapshot fence2 = consumer.snapshot();
    const bool loudSeen = waitUntil(
        [&] { return consumer.snapshot().loudTotal >= fence2.loudTotal + 2; }, 3000);
    const ConsumerSnapshot afterLoud = consumer.snapshot();
    chk.check("bgm_unmute_loud_blocks_observed", loudSeen,
              "loud_before=" + std::to_string(fence2.loudTotal) + " loud_after=" +
                  std::to_string(afterLoud.loudTotal) + " last_peak16=" +
                  std::to_string(afterLoud.lastPeak));
  }

  // ---- Pause: silence blocks, frozen frames/clock/observer -----------------
  uint64_t framesAtPause = 0;
  uint64_t obsFramesAtPause = 0;
  uint64_t obsBlocksAtPause = 0;
  {
    const uint64_t baseEnq = runtime.telemetry().commandsEnqueued;
    const bool enq = runtime.enqueueCommand(makePauseCommand());
    chk.check("cmd_pause_enqueued", enq);
    const bool applied =
        enq && waitUntil(
                  [&] {
                    const Ps4AudioTelemetry t = runtime.telemetry();
                    return t.commandsEnqueued == baseEnq + 1 &&
                           t.commandsApplied == t.commandsEnqueued && t.paused && t.pauses == 1 &&
                           consumer.snapshot().currentSilentRun >= 3;
                  },
                  3000);
    chk.check("pause_applied_with_silence", applied,
              "paused=" + std::to_string(runtime.telemetry().paused ? 1 : 0) + " silent_run=" +
                  std::to_string(consumer.snapshot().currentSilentRun));
    const ConsumerSnapshot snapPause = consumer.snapshot();
    chk.check("pause_silence_run", snapPause.currentSilentRun >= 3,
              kvU("silent_run", snapPause.currentSilentRun));
    const Ps4AudioTelemetry tPause = runtime.telemetry();
    framesAtPause = tPause.framesRendered;
    obsFramesAtPause = probe.frames.load(std::memory_order_relaxed);
    obsBlocksAtPause = probe.blocks.load(std::memory_order_relaxed);
    const uint64_t pausedBlocksAtPause = tPause.pausedBlocks;
    const uint64_t callbacksAtPause = tPause.callbacks;
    std::this_thread::sleep_for(std::chrono::milliseconds(30));
    const Ps4AudioTelemetry tPause2 = runtime.telemetry();
    const uint64_t obsFrames2 = probe.frames.load(std::memory_order_relaxed);
    const uint64_t obsBlocks2 = probe.blocks.load(std::memory_order_relaxed);
    chk.check("pause_frames_frozen",
              tPause2.framesRendered == framesAtPause && tPause2.callbacks == callbacksAtPause,
              "frames_before=" + std::to_string(framesAtPause) + " frames_after=" +
                  std::to_string(tPause2.framesRendered) + " callbacks_before=" +
                  std::to_string(callbacksAtPause) + " callbacks_after=" +
                  std::to_string(tPause2.callbacks));
    chk.check("pause_observer_frozen",
              obsFrames2 == obsFramesAtPause && obsBlocks2 == obsBlocksAtPause,
              "obs_frames_before=" + std::to_string(obsFramesAtPause) + " obs_frames_after=" +
                  std::to_string(obsFrames2) + " obs_blocks_before=" +
                  std::to_string(obsBlocksAtPause) + " obs_blocks_after=" +
                  std::to_string(obsBlocks2));
    chk.check("pause_blocks_grow", tPause2.pausedBlocks > pausedBlocksAtPause,
              "paused_blocks_before=" + std::to_string(pausedBlocksAtPause) + " after=" +
                  std::to_string(tPause2.pausedBlocks));
    chk.check("pause_telemetry_still_paused",
              tPause2.paused && tPause2.running && !tPause2.clockPlaying && tPause2.pauses == 1,
              "paused=" + std::to_string(tPause2.paused ? 1 : 0) + " clock_playing=" +
                  std::to_string(tPause2.clockPlaying ? 1 : 0));
  }
  // ---- Resume --------------------------------------------------------------
  {
    const uint64_t baseEnq = runtime.telemetry().commandsEnqueued;
    const bool enq = runtime.enqueueCommand(makeResumeCommand());
    chk.check("cmd_resume_enqueued", enq);
    const bool applied =
        enq && waitUntil(
                  [&] {
                    const Ps4AudioTelemetry t = runtime.telemetry();
                    return t.commandsEnqueued == baseEnq + 1 &&
                           t.commandsApplied == t.commandsEnqueued && !t.paused && t.resumes == 1;
                  },
                  3000);
    chk.check("resume_applied", applied,
              "paused=" + std::to_string(runtime.telemetry().paused ? 1 : 0) + " resumes=" +
                  std::to_string(runtime.telemetry().resumes));
    const bool rendering = waitUntil(
        [&] {
          const Ps4AudioTelemetry t = runtime.telemetry();
          return t.framesRendered > framesAtPause &&
                 probe.frames.load(std::memory_order_relaxed) > obsFramesAtPause &&
                 consumer.snapshot().currentNonSilentRun >= 2;
        },
        3000);
    const ConsumerSnapshot snapResume = consumer.snapshot();
    chk.check("resume_rendering_and_signal", rendering,
              "frames=" + std::to_string(runtime.telemetry().framesRendered) + " frames_at_pause=" +
                  std::to_string(framesAtPause) + " non_silent_run=" +
                  std::to_string(snapResume.currentNonSilentRun));
  }

  // ---- Seek clock ----------------------------------------------------------
  {
    const uint64_t cbBefore = runtime.telemetry().callbacks;
    const bool enq = runtime.seek(12.5);
    chk.check("seek_enqueued", enq);
    const uint64_t expectedCommands = kExpectedCommandCount - 1;  // 5 applied so far; stop-all later
    const bool applied =
        enq && waitUntil(
                  [&] {
                    const Ps4AudioTelemetry t = runtime.telemetry();
                    return t.commandsEnqueued == expectedCommands &&
                           t.commandsApplied == t.commandsEnqueued && t.seeks == 1;
                  },
                  3000);
    chk.check("seek_applied", applied,
              "applied=" + std::to_string(runtime.telemetry().commandsApplied) + " seeks=" +
                  std::to_string(runtime.telemetry().seeks));
    const bool advanced =
        waitUntil([&] { return runtime.telemetry().callbacks >= cbBefore + 2; }, 3000);
    const Ps4AudioClockState clk = runtime.clockState();
    const double maxTime =
        12.5 + static_cast<double>(clk.mediaFrames) / static_cast<double>(kSmokeSampleRate) + 1e-6;
    const bool baseOk = advanced && clk.baseSeconds == 12.5 && clk.mediaTimeSeconds > 12.5 &&
                        clk.mediaTimeSeconds <= maxTime && clk.sampleRate == kSmokeSampleRate;
    chk.check("clock_seek_base_and_time", baseOk,
              kvD("base_seconds", clk.baseSeconds) + " " + kvD("media_time_seconds", clk.mediaTimeSeconds) +
                  " " + kvD("max_time", maxTime));
    chk.check("clock_running_playing",
              clk.running && clk.playing && clk.mediaFrames > 0 && clk.submittedFrames > 0 &&
                  clk.underrunEvents == 0,
              std::string("running=") + (clk.running ? "1" : "0") + " playing=" +
                  (clk.playing ? "1" : "0") + " media_frames=" + std::to_string(clk.mediaFrames));
    if (log != nullptr) {
      std::fprintf(log,
                   "audio_smoke: clock seek base_seconds=%.6f media_time_seconds=%.6f media_frames=%llu\n",
                   clk.baseSeconds, clk.mediaTimeSeconds,
                   static_cast<unsigned long long>(clk.mediaFrames));
    }
  }

  // ---- Hardware port volume ------------------------------------------------
  {
    std::string volErr;
    const bool setOk = runtime.setVolume(16384, 24576, &volErr);
    chk.check("hw_volume_set", setOk, setOk ? std::string() : volErr);
    const Ps4AudioTelemetry tVol = runtime.telemetry();
    chk.check("hw_volume_telemetry",
              tVol.hardwareVolumeLeft == 16384 && tVol.hardwareVolumeRight == 24576 &&
                  runtime.backend().volumeLeft() == 16384 && runtime.backend().volumeRight() == 24576,
              "left=" + std::to_string(tVol.hardwareVolumeLeft) + " right=" +
                  std::to_string(tVol.hardwareVolumeRight));
    volErr.clear();
    const bool bad = runtime.setVolume(-1, 0, &volErr);
    const Ps4AudioTelemetry tBad = runtime.telemetry();
    chk.check("hw_volume_invalid_rejected",
              !bad && !volErr.empty() && tBad.hardwareVolumeLeft == 16384 &&
                  tBad.hardwareVolumeRight == 24576,
              "err=" + volErr + " left=" + std::to_string(tBad.hardwareVolumeLeft) + " right=" +
                  std::to_string(tBad.hardwareVolumeRight));
    std::string restoreErr;
    const bool restored = runtime.setVolume(32768, 32768, &restoreErr);
    chk.check("hw_volume_restore",
              restored && runtime.backend().volumeLeft() == 32768 &&
                  runtime.backend().volumeRight() == 32768,
              "err=" + restoreErr);
  }

  // ---- Software mute -------------------------------------------------------
  {
    const uint64_t framesBeforeMute = runtime.telemetry().framesRendered;
    runtime.setMuted(true);
    const bool muteSilence = waitUntil(
        [&] {
          const Ps4AudioTelemetry t = runtime.telemetry();
          return t.muted && t.framesRendered >= framesBeforeMute + 2 * kSmokeBlockFrames &&
                 consumer.snapshot().currentSilentRun >= 3;
        },
        3000);
    const Ps4AudioTelemetry tMuted = runtime.telemetry();
    chk.check("software_mute_emits_silence", muteSilence,
              "muted=" + std::to_string(tMuted.muted ? 1 : 0) + " silent_run=" +
                  std::to_string(consumer.snapshot().currentSilentRun));
    chk.check("software_mute_telemetry",
              tMuted.muted && tMuted.framesRendered > framesBeforeMute && tMuted.clockPlaying,
              "muted=" + std::to_string(tMuted.muted ? 1 : 0) + " frames_before=" +
                  std::to_string(framesBeforeMute) + " frames_after=" +
                  std::to_string(tMuted.framesRendered));
    runtime.setMuted(false);
    const bool unmuteSignal = waitUntil(
        [&] {
          const Ps4AudioTelemetry t = runtime.telemetry();
          return !t.muted && consumer.snapshot().currentNonSilentRun >= 2;
        },
        3000);
    chk.check("software_unmute_restores_signal", unmuteSignal,
              "muted=" + std::to_string(runtime.telemetry().muted ? 1 : 0) + " non_silent_run=" +
                  std::to_string(consumer.snapshot().currentNonSilentRun));
  }

  // ---- StopAllVoices: BGM 400 ms fade-out, SE/voice immediate ---------------
  {
    const uint64_t baseEnq = runtime.telemetry().commandsEnqueued;
    const bool enq = runtime.enqueueCommand(makeStopAllVoicesCommand());
    chk.check("cmd_stop_all_enqueued", enq);
    const bool applied =
        enq && waitUntil(
                  [&] {
                    const Ps4AudioTelemetry t = runtime.telemetry();
                    return t.commandsEnqueued == kExpectedCommandCount &&
                           t.commandsApplied == t.commandsEnqueued && t.commandsPending == 0;
                  },
                  3000);
    chk.check("cmd_stop_all_applied", applied,
              "applied=" + std::to_string(runtime.telemetry().commandsApplied) + " enqueued=" +
                  std::to_string(runtime.telemetry().commandsEnqueued));
    (void)baseEnq;
    const bool silence = waitUntil(
        [&] { return consumer.snapshot().currentSilentRun >= kExpectedStopSilentRun; }, 3000);
    const ConsumerSnapshot snapStop = consumer.snapshot();
    chk.check("stop_all_silence_observed", silence,
              "silent_run=" + std::to_string(snapStop.currentSilentRun) + " required=" +
                  std::to_string(kExpectedStopSilentRun));
    const Ps4AudioTelemetry tRunning = runtime.telemetry();
    chk.check("commands_drained",
              tRunning.commandsEnqueued == kExpectedCommandCount &&
                  tRunning.commandsApplied == kExpectedCommandCount &&
                  tRunning.commandsDropped == 0 && tRunning.commandsPending == 0 &&
                  tRunning.commandMaxDepth >= 1 && tRunning.pauses == 1 && tRunning.resumes == 1 &&
                  tRunning.seeks == 1,
              "enqueued=" + std::to_string(tRunning.commandsEnqueued) + " applied=" +
                  std::to_string(tRunning.commandsApplied) + " dropped=" +
                  std::to_string(tRunning.commandsDropped) + " max_depth=" +
                  std::to_string(tRunning.commandMaxDepth));
  }

  // ---- Orderly shutdown: hold consumer, stop (drains ring), join, close ----
  consumer.hold();
  (void)runtime.backend().fakeDevice().waitForQueuedBlocks(2, 3000);
  consumer.requestStop();
  runtime.stop();
  consumer.join();

  const Ps4AudioTelemetry tStopped = runtime.telemetry();
  FakePs4AudioOutDevice& fake = runtime.backend().fakeDevice();
  const uint64_t drainCallsStopped = fake.drainCalls();
  const uint64_t drainedFramesStopped = fake.drainedFrames();
  const uint64_t consumedFramesStopped = fake.consumedFrames();
  const uint64_t submittedFramesStopped = fake.submittedFrames();
  const uint64_t overrunEventsStopped = fake.overrunEvents();
  const uint64_t underrunEventsStopped = fake.underrunEvents();
  const uint64_t closeCallsBeforeClose = fake.closeCalls();
  const uint64_t probeFramesStopped = probe.frames.load(std::memory_order_relaxed);
  const uint64_t probeBlocksStopped = probe.blocks.load(std::memory_order_relaxed);
  const uint32_t probeRate = probe.lastSampleRate.load(std::memory_order_relaxed);
  const uint64_t probeFirstBlock = probe.firstBlockFrames.load(std::memory_order_relaxed);
  const Ps4AudioClockState clkFinal = runtime.clockState();

  runtime.close();
  const Ps4AudioTelemetry tClosed = runtime.telemetry();
  const uint64_t closeCallsAfterClose = fake.closeCalls();

  // ---- Telemetry / backend checks after stop -------------------------------
  chk.check("telemetry_stopped_state",
            tStopped.open && !tStopped.running && !tStopped.paused && !tStopped.muted &&
                tStopped.deviceHandle >= 1 && tStopped.outputGain == 1.0f &&
                tStopped.hardwareVolumeLeft == 32768 && tStopped.hardwareVolumeRight == 32768,
            std::string("open=") + (tStopped.open ? "1" : "0") + " running=" +
                (tStopped.running ? "1" : "0") + " handle=" + std::to_string(tStopped.deviceHandle));
  chk.check("telemetry_block_accounting",
            tStopped.blocksRendered == tStopped.callbacks && tStopped.callbacks > 0 &&
                tStopped.pausedBlocks > 0 &&
                tStopped.framesRendered == tStopped.callbacks * kSmokeBlockFrames &&
                tStopped.framesSubmitted == tStopped.blocksSubmitted * kSmokeBlockFrames &&
                tStopped.framesSubmitted > 0 &&
                tStopped.callbacks + tStopped.pausedBlocks >= tStopped.blocksSubmitted &&
                tStopped.blocksSubmitted + 1 >= tStopped.callbacks + tStopped.pausedBlocks,
            "callbacks=" + std::to_string(tStopped.callbacks) + " paused_blocks=" +
                std::to_string(tStopped.pausedBlocks) + " blocks_submitted=" +
                std::to_string(tStopped.blocksSubmitted) + " frames_rendered=" +
                std::to_string(tStopped.framesRendered) + " frames_submitted=" +
                std::to_string(tStopped.framesSubmitted));
  chk.check("telemetry_error_counters",
            tStopped.deviceErrors == 0 && tStopped.lastDeviceError == 0 &&
                tStopped.underrunEvents == 0 && tStopped.underrunFrames == 0 &&
                tStopped.overrunEvents == 0 && tStopped.overrunFrames == 0,
            "device_errors=" + std::to_string(tStopped.deviceErrors) + " last_error=" +
                std::to_string(tStopped.lastDeviceError) + " underruns=" +
                std::to_string(tStopped.underrunEvents) + " overruns=" +
                std::to_string(tStopped.overrunEvents));
  chk.check("telemetry_command_counters",
            tStopped.commandsEnqueued == kExpectedCommandCount &&
                tStopped.commandsApplied == kExpectedCommandCount &&
                tStopped.commandsDropped == 0 && tStopped.commandsPending == 0 &&
                tStopped.commandMaxDepth >= 1 && tStopped.pauses == 1 && tStopped.resumes == 1 &&
                tStopped.seeks == 1,
            "enqueued=" + std::to_string(tStopped.commandsEnqueued) + " applied=" +
                std::to_string(tStopped.commandsApplied) + " dropped=" +
                std::to_string(tStopped.commandsDropped) + " max_depth=" +
                std::to_string(tStopped.commandMaxDepth) + " pauses=" + std::to_string(tStopped.pauses) +
                " resumes=" + std::to_string(tStopped.resumes) + " seeks=" + std::to_string(tStopped.seeks));
  chk.check("fake_device_drained_on_stop",
            drainCallsStopped == 1 && drainedFramesStopped > 0,
            "drain_calls=" + std::to_string(drainCallsStopped) + " drained_frames=" +
                std::to_string(drainedFramesStopped));
  chk.check("fake_device_frame_conservation",
            consumedFramesStopped + drainedFramesStopped == submittedFramesStopped &&
                submittedFramesStopped == tStopped.framesSubmitted && overrunEventsStopped == 0 &&
                underrunEventsStopped == 0,
            "consumed=" + std::to_string(consumedFramesStopped) + " drained=" +
                std::to_string(drainedFramesStopped) + " submitted=" +
                std::to_string(submittedFramesStopped) + " runtime_submitted=" +
                std::to_string(tStopped.framesSubmitted));
  chk.check("probe_matches_runtime",
            probeFramesStopped == tStopped.framesRendered &&
                probeBlocksStopped == tStopped.callbacks && probeRate == kSmokeSampleRate &&
                probeFirstBlock == kSmokeBlockFrames,
            "probe_frames=" + std::to_string(probeFramesStopped) + " frames_rendered=" +
                std::to_string(tStopped.framesRendered) + " probe_blocks=" +
                std::to_string(probeBlocksStopped) + " callbacks=" +
                std::to_string(tStopped.callbacks) + " probe_rate=" + std::to_string(probeRate) +
                " first_block=" + std::to_string(probeFirstBlock));
  chk.check("clock_final",
            !clkFinal.running && !clkFinal.playing && clkFinal.sampleRate == kSmokeSampleRate &&
                clkFinal.mediaFrames == tStopped.framesRendered && clkFinal.baseSeconds == 12.5 &&
                clkFinal.mediaTimeSeconds >= 12.5 &&
                clkFinal.submittedFrames == tStopped.framesSubmitted && clkFinal.underrunEvents == 0,
            std::string("running=") + (clkFinal.running ? "1" : "0") + " base=" +
                std::to_string(clkFinal.baseSeconds) + " media_frames=" +
                std::to_string(clkFinal.mediaFrames) + " frames_rendered=" +
                std::to_string(tStopped.framesRendered));
  chk.check("runtime_closed",
            !tClosed.open && !tClosed.running && tClosed.deviceHandle == -1 &&
                closeCallsBeforeClose == 0 && closeCallsAfterClose == 1 && !fake.portOpen() &&
                fake.submittedFrames() == submittedFramesStopped,
            std::string("open=") + (tClosed.open ? "1" : "0") + " running=" +
                (tClosed.running ? "1" : "0") + " handle=" + std::to_string(tClosed.deviceHandle) +
                " close_calls=" + std::to_string(closeCallsAfterClose));

  // ---- Controller post-stop state (quiescent: audio thread joined) ---------
  const CueControllerStats st = controller.stats();
  chk.check("controller_frames_match_runtime",
            st.framesRendered == tStopped.framesRendered && controller.frameClock() == st.framesRendered,
            "controller_frames=" + std::to_string(st.framesRendered) + " runtime_frames=" +
                std::to_string(tStopped.framesRendered) + " frame_clock=" +
                std::to_string(controller.frameClock()));
  chk.check("controller_bgm_stats",
            st.bgmStarted == 1 && st.bgmFinished == 0 && st.bgmStopped == 1,
            "started=" + std::to_string(st.bgmStarted) + " finished=" +
                std::to_string(st.bgmFinished) + " stopped=" + std::to_string(st.bgmStopped));
  chk.check("controller_se_stats",
            st.seStarted == 2 && st.seFinished == 1 && st.seStopped == 1 && st.seStolen == 0 &&
                st.poolFullRejects == 0 && st.perCueRejects == 0,
            "started=" + std::to_string(st.seStarted) + " finished=" +
                std::to_string(st.seFinished) + " stopped=" + std::to_string(st.seStopped) +
                " stolen=" + std::to_string(st.seStolen));
  chk.check("controller_voice_stats",
            st.voiceStarted == 2 && st.voiceQueued == 1 && st.voiceFinished == 2 &&
                st.voiceStopped == 0 && st.voiceRejected == 0,
            "started=" + std::to_string(st.voiceStarted) + " queued=" +
                std::to_string(st.voiceQueued) + " finished=" + std::to_string(st.voiceFinished) +
                " stopped=" + std::to_string(st.voiceStopped) + " rejected=" +
                std::to_string(st.voiceRejected));
  chk.check("controller_no_missing_assets", st.missingAssets == 0,
            kvU("missing_assets", st.missingAssets));
  chk.check("controller_post_stop_state",
            controller.bgmStatus(BgmSlot::A).state == BgmSlotState::Idle &&
                controller.activeBgmCount() == 0 && controller.activeSeCount() == 0 &&
                controller.activeVoiceCount() == 0 && !controller.voicePrimaryActive() &&
                !controller.voiceQueued(),
            std::string("bgm_state=") + bgmSlotStateName(controller.bgmStatus(BgmSlot::A).state) +
                " active_bgm=" + std::to_string(controller.activeBgmCount()) + " active_se=" +
                std::to_string(controller.activeSeCount()) + " active_voice=" +
                std::to_string(controller.activeVoiceCount()));
  chk.check("controller_bus_state",
            !controller.busMuted(BusId::BGM) && !controller.busMuted(BusId::Master) &&
                controller.duckFactor() == 1.0f,
            std::string("bgm_muted=") + (controller.busMuted(BusId::BGM) ? "1" : "0") + " master_muted=" +
                (controller.busMuted(BusId::Master) ? "1" : "0") + " " + kvF("duck_factor", controller.duckFactor()));
  const EventSummary ev = summarizeEvents(controller.events());
  chk.check("controller_event_counts",
            ev.bgmStarted == 1 && ev.bgmFinished == 0 && ev.bgmStopped == 1 && ev.seStarted == 2 &&
                ev.seFinished == 1 && ev.seStopped == 1 && ev.seStolen == 0 && ev.voiceStarted == 2 &&
                ev.voiceQueued == 1 && ev.voiceFinished == 2 && ev.voiceStopped == 0 &&
                ev.voiceRejected == 0 && ev.total == 11,
            "bgm_started=" + std::to_string(ev.bgmStarted) + " bgm_stopped=" +
                std::to_string(ev.bgmStopped) + " se_started=" + std::to_string(ev.seStarted) +
                " se_finished=" + std::to_string(ev.seFinished) + " se_stopped=" +
                std::to_string(ev.seStopped) + " voice_started=" + std::to_string(ev.voiceStarted) +
                " voice_queued=" + std::to_string(ev.voiceQueued) + " voice_finished=" +
                std::to_string(ev.voiceFinished) + " total=" + std::to_string(ev.total));
  chk.check("voice_promotion_in_hash_window",
            ev.primaryStartedSeen && ev.primaryFinishedSeen && ev.queuedStartedSeen &&
                ev.queuedFinishedSeen && ev.queuedEventSeen && ev.primaryStartedFrame == 0 &&
                ev.queuedEventFrame == 0 && ev.queuedStartedFrame >= ev.primaryFinishedFrame &&
                ev.primaryFinishedFrame > 0 && ev.primaryFinishedFrame <= kHashWindowFrames &&
                ev.queuedFinishedFrame <= kHashWindowFrames,
            "primary_start=" + std::to_string(ev.primaryStartedFrame) + " primary_finish=" +
                std::to_string(ev.primaryFinishedFrame) + " queued_start=" +
                std::to_string(ev.queuedStartedFrame) + " queued_finish=" +
                std::to_string(ev.queuedFinishedFrame) + " queued_event=" +
                std::to_string(ev.queuedEventFrame));
  if (synthetic) {
    chk.check("provider_synthetic_loads",
              syntheticProvider->uniqueClipsLoaded() == 5 && syntheticProvider->wavReads() == 5 &&
                  syntheticProvider->streamOpens() == 1 && syntheticProvider->clipFailures() == 0,
              "unique_clips=" + std::to_string(syntheticProvider->uniqueClipsLoaded()) +
                  " loads=" + std::to_string(syntheticProvider->wavReads()) + " stream_opens=" +
                  std::to_string(syntheticProvider->streamOpens()) + " failures=" +
                  std::to_string(syntheticProvider->clipFailures()));
  } else {
    chk.check("provider_real_loads",
              wavProvider->validatedFrames() == kExpectedValidatedFrames &&
                  wavProvider->uniqueClipsLoaded() == 5 && wavProvider->wavReads() == 5 &&
                  wavProvider->streamOpens() == 1 && wavProvider->clipFailures() == 0,
              "validated_frames=" + std::to_string(wavProvider->validatedFrames()) +
                  " unique_clips=" + std::to_string(wavProvider->uniqueClipsLoaded()) +
                  " wav_reads=" + std::to_string(wavProvider->wavReads()) + " stream_opens=" +
                  std::to_string(wavProvider->streamOpens()) + " failures=" +
                  std::to_string(wavProvider->clipFailures()) + " last_error=" + wavProvider->lastError());
  }

  const ConsumerSnapshot finalSnap = consumer.snapshot();
  result.capturedFrames = finalSnap.framesCaptured;

  // ---- Optional host artifacts (summary text + hash-window capture WAV) ----
  const std::vector<int16_t> capture = consumer.captureCopy();
  const uint64_t captureFrames = static_cast<uint64_t>(capture.size() / kSmokeChannels);
  chk.check("capture_hash_window_exact",
            captureFrames == kHashWindowFrames && finalSnap.shortReads == 0,
            kvU("capture_frames", captureFrames));

  if (log != nullptr) {
    const unsigned long long validatedFrames =
        synthetic ? 0ULL : static_cast<unsigned long long>(wavProvider->validatedFrames());
    const unsigned long long uniqueClips =
        synthetic ? static_cast<unsigned long long>(syntheticProvider->uniqueClipsLoaded())
                  : static_cast<unsigned long long>(wavProvider->uniqueClipsLoaded());
    const unsigned long long wavReads =
        synthetic ? static_cast<unsigned long long>(syntheticProvider->wavReads())
                  : static_cast<unsigned long long>(wavProvider->wavReads());
    const unsigned long long streamOpens =
        synthetic ? static_cast<unsigned long long>(syntheticProvider->streamOpens())
                  : static_cast<unsigned long long>(wavProvider->streamOpens());
    std::fprintf(log,
                 "audio_smoke: provider assets=%s unique_clips=%llu wav_reads=%llu stream_opens=%llu "
                 "clip_failures=0 validated_frames=%llu\n",
                 synthetic ? "synthetic" : "real", uniqueClips, wavReads, streamOpens,
                 validatedFrames);
    std::fprintf(log,
                 "audio_smoke: runtime blocks_submitted=%llu frames_submitted=%llu callbacks=%llu "
                 "paused_blocks=%llu frames_rendered=%llu consumed_frames=%llu drained_frames=%llu "
                 "drain_calls=%llu\n",
                 static_cast<unsigned long long>(tStopped.blocksSubmitted),
                 static_cast<unsigned long long>(tStopped.framesSubmitted),
                 static_cast<unsigned long long>(tStopped.callbacks),
                 static_cast<unsigned long long>(tStopped.pausedBlocks),
                 static_cast<unsigned long long>(tStopped.framesRendered),
                 static_cast<unsigned long long>(consumedFramesStopped),
                 static_cast<unsigned long long>(drainedFramesStopped),
                 static_cast<unsigned long long>(drainCallsStopped));
    std::fprintf(log,
                 "audio_smoke: telemetry commands_enqueued=%llu commands_applied=%llu "
                 "commands_dropped=%llu command_max_depth=%llu pauses=%llu resumes=%llu seeks=%llu "
                 "device_errors=%llu underrun_events=%llu overrun_events=%llu\n",
                 static_cast<unsigned long long>(tStopped.commandsEnqueued),
                 static_cast<unsigned long long>(tStopped.commandsApplied),
                 static_cast<unsigned long long>(tStopped.commandsDropped),
                 static_cast<unsigned long long>(tStopped.commandMaxDepth),
                 static_cast<unsigned long long>(tStopped.pauses),
                 static_cast<unsigned long long>(tStopped.resumes),
                 static_cast<unsigned long long>(tStopped.seeks),
                 static_cast<unsigned long long>(tStopped.deviceErrors),
                 static_cast<unsigned long long>(tStopped.underrunEvents),
                 static_cast<unsigned long long>(tStopped.overrunEvents));
    std::fprintf(log,
                 "audio_smoke: clock final_base_seconds=%.6f media_frames=%llu media_time_seconds=%.6f "
                 "submitted_frames=%llu\n",
                 clkFinal.baseSeconds, static_cast<unsigned long long>(clkFinal.mediaFrames),
                 clkFinal.mediaTimeSeconds, static_cast<unsigned long long>(clkFinal.submittedFrames));
    std::fprintf(log, "audio_smoke: probe frames=%llu blocks=%llu sample_rate=%u first_block_frames=%llu\n",
                 static_cast<unsigned long long>(probeFramesStopped),
                 static_cast<unsigned long long>(probeBlocksStopped), static_cast<unsigned>(probeRate),
                 static_cast<unsigned long long>(probeFirstBlock));
    std::fprintf(log,
                 "audio_smoke: controller events total=%llu bgm_started=%llu bgm_stopped=%llu "
                 "se_started=%llu se_finished=%llu se_stopped=%llu voice_started=%llu voice_queued=%llu "
                 "voice_finished=%llu voice_stopped=%llu\n",
                 static_cast<unsigned long long>(ev.total),
                 static_cast<unsigned long long>(ev.bgmStarted),
                 static_cast<unsigned long long>(ev.bgmStopped),
                 static_cast<unsigned long long>(ev.seStarted),
                 static_cast<unsigned long long>(ev.seFinished),
                 static_cast<unsigned long long>(ev.seStopped),
                 static_cast<unsigned long long>(ev.voiceStarted),
                 static_cast<unsigned long long>(ev.voiceQueued),
                 static_cast<unsigned long long>(ev.voiceFinished),
                 static_cast<unsigned long long>(ev.voiceStopped));
    std::fprintf(log,
                 "audio_smoke: controller voice_frames primary_start=%llu primary_finish=%llu "
                 "queued_start=%llu queued_finish=%llu queued_event=%llu\n",
                 static_cast<unsigned long long>(ev.primaryStartedFrame),
                 static_cast<unsigned long long>(ev.primaryFinishedFrame),
                 static_cast<unsigned long long>(ev.queuedStartedFrame),
                 static_cast<unsigned long long>(ev.queuedFinishedFrame),
                 static_cast<unsigned long long>(ev.queuedEventFrame));
    std::fprintf(log,
                 "audio_smoke: controller stats bgm_started=%llu bgm_stopped=%llu se_started=%llu "
                 "se_finished=%llu se_stopped=%llu voice_started=%llu voice_queued=%llu "
                 "voice_finished=%llu missing_assets=%llu frames_rendered=%llu\n",
                 static_cast<unsigned long long>(st.bgmStarted),
                 static_cast<unsigned long long>(st.bgmStopped),
                 static_cast<unsigned long long>(st.seStarted),
                 static_cast<unsigned long long>(st.seFinished),
                 static_cast<unsigned long long>(st.seStopped),
                 static_cast<unsigned long long>(st.voiceStarted),
                 static_cast<unsigned long long>(st.voiceQueued),
                 static_cast<unsigned long long>(st.voiceFinished),
                 static_cast<unsigned long long>(st.missingAssets),
                 static_cast<unsigned long long>(st.framesRendered));
  }

  if (!options.outDir.empty()) {
    namespace fs = std::filesystem;
    std::error_code ec;
    fs::create_directories(options.outDir, ec);
    bool dirOk = !ec;
    if (!dirOk && log != nullptr) {
      std::fprintf(log, "audio_smoke: out_dir_error=%s\n", ec.message().c_str());
    }

    // Capture WAV: exactly the 140-block hash window S16 stereo device bytes.
    bool captureOk = false;
    std::string capturePath = joinAssetPath(options.outDir, "audio_smoke_capture.wav");
    std::string wavErr;
    if (dirOk) {
      WavStreamWriter writer;
      captureOk = writer.open(capturePath, kSmokeSampleRate, kSmokeChannels, SampleFormat::Int16,
                              &wavErr) &&
                  writer.writePcm16(capture.data(), captureFrames, &wavErr) &&
                  writer.finish(&wavErr);
      if (!captureOk) {
        writer.close();
        if (log != nullptr) {
          std::fprintf(log, "audio_smoke: capture_wav_error=%s\n", wavErr.c_str());
        }
      }
    }
    chk.check("output_capture_wav_written", captureOk,
              captureOk ? std::string() : ("path=" + capturePath + " err=" + wavErr));

    // Summary text (written with counts including the summary check itself).
    const bool provisionalOk = chk.failed == 0;
    const int summaryPassed = chk.passed + 1;
    const int summaryFailed = chk.failed;
    std::string summaryPath = joinAssetPath(options.outDir, "audio_smoke_summary.txt");
    bool summaryOk = false;
    if (dirOk) {
      std::FILE* file = std::fopen(summaryPath.c_str(), "wb");
      if (file != nullptr) {
        std::fprintf(file, "mode=host\n");
        std::fprintf(file, "assets=%s\n", synthetic ? "synthetic" : "real");
        std::fprintf(file, "real_assets=%s\n", synthetic ? "absent" : "present");
        std::fprintf(file, "manifest=%s\n", options.paths.manifestPath.c_str());
        std::fprintf(file, "assets_dir=%s\n", options.paths.assetsDir.c_str());
        std::fprintf(file, "hash_window_blocks=%llu\n",
                     static_cast<unsigned long long>(kHashWindowBlocks));
        std::fprintf(file, "hash_window_frames=%llu\n",
                     static_cast<unsigned long long>(kHashWindowFrames));
        std::fprintf(file, "runtime_hash=%s\n", internal::hex64(hashSnap.hashValue).c_str());
        std::fprintf(file, "reference_hash=%s\n", internal::hex64(refHash).c_str());
        std::fprintf(file, "hash_match=%d\n", hashMatch ? 1 : 0);
        std::fprintf(file, "hash_window_min_peak16=%d\n",
                     static_cast<int>(hashSnap.hashWindowMinPeak));
        std::fprintf(file, "hash_window_max_peak16=%d\n",
                     static_cast<int>(hashSnap.hashWindowMaxPeak));
        std::fprintf(file, "frames_rendered=%llu\n",
                     static_cast<unsigned long long>(tStopped.framesRendered));
        std::fprintf(file, "frames_submitted=%llu\n",
                     static_cast<unsigned long long>(tStopped.framesSubmitted));
        std::fprintf(file, "callbacks=%llu\n",
                     static_cast<unsigned long long>(tStopped.callbacks));
        std::fprintf(file, "paused_blocks=%llu\n",
                     static_cast<unsigned long long>(tStopped.pausedBlocks));
        std::fprintf(file, "consumed_frames=%llu\n",
                     static_cast<unsigned long long>(consumedFramesStopped));
        std::fprintf(file, "drained_frames=%llu\n",
                     static_cast<unsigned long long>(drainedFramesStopped));
        std::fprintf(file, "drain_calls=%llu\n",
                     static_cast<unsigned long long>(drainCallsStopped));
        std::fprintf(file, "commands_enqueued=%llu\n",
                     static_cast<unsigned long long>(tStopped.commandsEnqueued));
        std::fprintf(file, "commands_applied=%llu\n",
                     static_cast<unsigned long long>(tStopped.commandsApplied));
        std::fprintf(file, "clock_base_seconds=%.6f\n", clkFinal.baseSeconds);
        std::fprintf(file, "clock_media_time_seconds=%.6f\n", clkFinal.mediaTimeSeconds);
        std::fprintf(file, "probe_frames=%llu\n",
                     static_cast<unsigned long long>(probeFramesStopped));
        std::fprintf(file, "probe_blocks=%llu\n",
                     static_cast<unsigned long long>(probeBlocksStopped));
        std::fprintf(file, "voice_primary_finish_frame=%llu\n",
                     static_cast<unsigned long long>(ev.primaryFinishedFrame));
        std::fprintf(file, "voice_queued_start_frame=%llu\n",
                     static_cast<unsigned long long>(ev.queuedStartedFrame));
        std::fprintf(file, "voice_queued_finish_frame=%llu\n",
                     static_cast<unsigned long long>(ev.queuedFinishedFrame));
        std::fprintf(file, "checks_passed=%d\n", summaryPassed);
        std::fprintf(file, "checks_failed=%d\n", summaryFailed);
        std::fprintf(file, "result=%s\n", provisionalOk ? "PASS" : "FAIL");
        const bool writeError = std::ferror(file) != 0;
        std::fclose(file);
        summaryOk = !writeError;
      }
    }
    chk.check("output_summary_written", summaryOk,
              summaryOk ? std::string() : ("path=" + summaryPath));
  }

  result.ok = chk.failed == 0;
  result.checksPassed = chk.passed;
  result.checksFailed = chk.failed;
  result.failure = chk.firstFailure;
  if (log != nullptr) {
    std::fprintf(log, "audio_smoke: checks_passed=%d checks_failed=%d\n", chk.passed, chk.failed);
    std::fprintf(log, "audio_smoke: result=%s\n", result.ok ? "PASS" : "FAIL");
    std::fflush(log);
  }
  return result;
}

}  // namespace dg::audio::smoke
