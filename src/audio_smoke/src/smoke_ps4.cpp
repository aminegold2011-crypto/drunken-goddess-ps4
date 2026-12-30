// PS4 real-time runner for the AudioOut smoke (task p64).
//
// Compiled only for __ORBIS__ (OpenOrbis libSceAudioOut). Drives the real
// device path: CueController + WavAssetProvider (real staged converted WAVs) ->
// Ps4AudioRuntime audio thread -> Ps4AudioOutBackend -> sceAudioOutOutput on
// the MAIN port (48000 Hz, S16 stereo, 1024-frame blocks). Because the console
// device cannot be captured from the process, this runner checks telemetry,
// the audio-thread clock observer, command application and post-stop
// controller state in real time (sceKernelUsleep timeline). Device audibility,
// routing, DMA latency and error codes are console-PENDING and listed in
// docs/ps4/audio_smoke.md; the host runner separately proves bit-exact
// runtime-vs-reference output through the blocking fake device.

#if defined(__ORBIS__)

#include "dg/audio_smoke/smoke_scenario.hpp"

#include "smoke_internal.hpp"

#include "dg/audio/audio_types.hpp"
#include "dg/audio/cue_controller.hpp"
#include "dg/audio/cue_manifest.hpp"
#include "dg/audio/ps4_audio_out_backend.hpp"
#include "dg/audio/ps4_audio_runtime.hpp"

#include <orbis/libkernel.h>

#include <cstdint>
#include <cstdio>
#include <limits>
#include <memory>
#include <string>
#include <utility>
#include <vector>

namespace dg::audio::smoke {

namespace {

constexpr uint64_t kPs4ExpectedCommands = 8;  // pause, resume, mute, unmute, gain, gain restore, seek, stop-all
constexpr uint64_t kPs4ScenarioSeed = 0x6441ULL;

void sleepMs(uint32_t ms) { sceKernelUsleep(ms * 1000u); }

template <typename Pred>
bool waitPs4(Pred predicate, uint32_t timeoutMs) {
  for (uint32_t waited = 0;; waited += 5) {
    if (predicate()) {
      return true;
    }
    if (waited >= timeoutMs) {
      return false;
    }
    sleepMs(5);
  }
}

std::string kv(const char* key, long long value) {
  return std::string(key) + "=" + std::to_string(value);
}

std::string kvU(const char* key, uint64_t value) {
  return std::string(key) + "=" + std::to_string(static_cast<unsigned long long>(value));
}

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

bool runPs4Smoke(const SmokePaths& paths, std::FILE* log, int* checksPassed, int* checksFailed) {
  internal::CheckLog chk;
  chk.log = log;

  const auto finish = [&]() -> bool {
    if (checksPassed != nullptr) *checksPassed = chk.passed;
    if (checksFailed != nullptr) *checksFailed = chk.failed;
    if (log != nullptr) {
      std::fprintf(log, "audio_smoke: device_capture=unavailable_on_ps4\n");
      std::fprintf(log,
                   "audio_smoke: console_pending=audibility,route,real_hw_samples,"
                   "blocking_cadence,dma_latency,error_codes_0x8026xxxx,suspend_resume\n");
      std::fprintf(log, "audio_smoke: checks_passed=%d checks_failed=%d\n", chk.passed, chk.failed);
      std::fprintf(log, "audio_smoke: result=%s\n", chk.failed == 0 ? "PASS" : "FAIL");
      std::fflush(log);
    }
    return chk.failed == 0;
  };

  if (log != nullptr) {
    std::fprintf(log, "audio_smoke: mode=ps4 assets=real assets_mode=full\n");
    std::fprintf(log, "audio_smoke: manifest_path=%s assets_dir=%s\n", paths.manifestPath.c_str(),
                 paths.assetsDir.c_str());
  }

  // ---- Manifest + staged asset table contract ------------------------------
  CueManifest manifest;
  std::string err;
  const bool manifestLoaded = manifest.loadFromFile(paths.manifestPath, &err);
  chk.check("manifest_loaded", manifestLoaded, manifestLoaded ? std::string() : err);
  if (!manifestLoaded) {
    return finish();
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
  if (!manifestOk) {
    return finish();
  }

  SmokeAssetTable table;
  std::string tableErr;
  const std::string tsvPath = joinAssetPath(paths.assetsDir, "audio_smoke_assets.tsv");
  const bool tableLoaded = table.loadFromTsv(tsvPath, &tableErr);
  chk.check("asset_table_loaded", tableLoaded, tableLoaded ? std::string() : tableErr);
  if (!tableLoaded) {
    return finish();
  }
  std::string contractErr;
  const bool tableOk = checkSmokeAssetTable(table, &contractErr);
  chk.check("asset_table_contract", tableOk, contractErr);
  if (!tableOk) {
    return finish();
  }
  std::string availDetail;
  const bool available = smokeRealAssetsAvailable(paths, &availDetail);
  chk.check("real_assets_available", available, available ? std::string() : availDetail);
  if (!available) {
    return finish();
  }
  if (log != nullptr) {
    std::fprintf(log,
                 "audio_smoke: asset_table tsv=%s records=%zu total_frames=%llu total_bytes=%llu\n",
                 tsvPath.c_str(), table.size(),
                 static_cast<unsigned long long>(kExpectedValidatedFrames),
                 static_cast<unsigned long long>(11993804ULL));
  }

  // ---- Direct-render reference hash (runtime device bytes are not capturable
  // on the console; computed here for the build/run record and to exercise the
  // exact same mixing path before opening the port). -------------------------
  uint64_t refHash = 0;
  uint64_t refFrames = 0;
  std::string refErr;
  const bool refOk = computeReferencePcmHash(paths, false, &refHash, &refFrames, &refErr);
  chk.check("reference_hash_computed", refOk, refOk ? std::string() : refErr);
  chk.check("reference_frames_exact", refOk && refFrames == kHashWindowFrames,
            kvU("frames", refFrames));
  if (!refOk && log != nullptr) {
    std::fprintf(log, "audio_smoke: reference_hash_error=%s\n", refErr.c_str());
  }
  if (refOk && log != nullptr) {
    std::fprintf(log,
                 "audio_smoke: hash_window blocks=%llu frames=%llu runtime_hash=unavailable_ps4 "
                 "reference_hash=%s\n",
                 static_cast<unsigned long long>(kHashWindowBlocks),
                 static_cast<unsigned long long>(refFrames), internal::hex64(refHash).c_str());
  }

  // ---- Real provider + controller + deterministic scenario ------------------
  WavAssetProvider provider(table, joinAssetPath(paths.assetsDir, "wav"));
  CueController controller(manifest, &provider);
  chk.check("controller_loaded", controller.isLoaded());
  if (!controller.isLoaded()) {
    return finish();
  }
  chk.check("controller_format",
            controller.sampleRate() == kSmokeSampleRate && controller.quantumFrames() == 64,
            kv("sample_rate", controller.sampleRate()) + " " + kv("quantum", controller.quantumFrames()));
  controller.setRandomSeed(kPs4ScenarioSeed);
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
    return finish();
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

  // ---- Runtime: real libSceAudioOut MAIN port, 48 kHz S16 stereo, 1024-block -
  Ps4AudioRuntimeConfig cfg;
  cfg.backend.portNo = 0;
  cfg.backend.blockFrames = kSmokeBlockFrames;
  cfg.backend.applyHardwareVolume = true;
  Ps4AudioRuntime runtime(cfg);
  SmokeClockProbe probe;
  probe.reset();
  runtime.setClockObserver(&SmokeClockProbe::bridge, &probe);

  std::string openErr;
  const bool opened = runtime.openWithController(
      AudioSpec{kSmokeSampleRate, kSmokeChannels}, &controller, &openErr);
  chk.check("runtime_open", opened, opened ? std::string() : openErr);
  if (!opened) {
    return finish();
  }
  {
    const Ps4AudioNegotiationResult neg = runtime.negotiation();
    const bool negOk = neg.match == Ps4AudioSpecMatch::Exact && neg.accepted &&
                       neg.requested.sampleRate == kSmokeSampleRate &&
                       neg.requested.channels == kSmokeChannels &&
                       neg.device.sampleRate == kSmokeSampleRate &&
                       neg.device.channels == kSmokeChannels && !neg.needsRateConversion &&
                       !neg.needsChannelConversion;
    chk.check("runtime_negotiation_exact", negOk,
              std::string("match=") + ps4AudioSpecMatchName(neg.match));
  }
  {
    const Ps4AudioTelemetry tOpen = runtime.telemetry();
    const bool tOk = tOpen.open && !tOpen.running && !tOpen.paused && !tOpen.muted &&
                     tOpen.blockFrames == kSmokeBlockFrames && tOpen.deviceHandle >= 0 &&
                     tOpen.sampleRate == kSmokeSampleRate && tOpen.channels == kSmokeChannels &&
                     tOpen.deviceErrors == 0 && tOpen.outputGain == 1.0f;
    chk.check("runtime_open_telemetry", tOk,
              std::string("open=") + (tOpen.open ? "1" : "0") + " running=" +
                  (tOpen.running ? "1" : "0") + " block_frames=" +
                  std::to_string(tOpen.blockFrames) + " handle=" + std::to_string(tOpen.deviceHandle));
  }
  const bool started = runtime.start();
  chk.check("runtime_start", started && runtime.isRunning());
  if (!started) {
    runtime.close();
    return finish();
  }

  const auto waitApplied = [&](uint64_t expected, uint32_t timeoutMs) {
    return waitPs4(
        [&] {
          const Ps4AudioTelemetry t = runtime.telemetry();
          return t.commandsEnqueued >= expected && t.commandsApplied >= expected &&
                 t.commandsPending == 0;
        },
        timeoutMs);
  };

  // ---- 1.5 s real-time playback: real WAVs through sceAudioOutOutput ---------
  sleepMs(1500);
  {
    const Ps4AudioTelemetry t1 = runtime.telemetry();
    const bool playingOk = t1.open && t1.running && !t1.paused && t1.callbacks > 0 &&
                           t1.framesRendered == t1.callbacks * kSmokeBlockFrames &&
                           t1.framesSubmitted > 0 && t1.framesSubmitted % kSmokeBlockFrames == 0 &&
                           t1.blocksSubmitted > 0 && t1.deviceErrors == 0 && t1.lastDeviceError == 0;
    chk.check("ps4_running_playback", playingOk,
              "running=" + std::to_string(t1.running ? 1 : 0) + " callbacks=" +
                  std::to_string(t1.callbacks) + " frames_submitted=" +
                  std::to_string(t1.framesSubmitted) + " device_errors=" +
                  std::to_string(t1.deviceErrors));
    if (log != nullptr) {
      std::fprintf(log,
                   "audio_smoke: ps4_playback callbacks=%llu paused_blocks=%llu "
                   "frames_rendered=%llu frames_submitted=%llu blocks_submitted=%llu\n",
                   static_cast<unsigned long long>(t1.callbacks),
                   static_cast<unsigned long long>(t1.pausedBlocks),
                   static_cast<unsigned long long>(t1.framesRendered),
                   static_cast<unsigned long long>(t1.framesSubmitted),
                   static_cast<unsigned long long>(t1.blocksSubmitted));
    }
  }

  // ---- Seek clock hook ------------------------------------------------------
  {
    const bool enq = runtime.seek(12.5);
    chk.check("seek_enqueued", enq);
    const bool applied = enq && waitApplied(1, 1500);
    chk.check("seek_applied", applied && runtime.telemetry().seeks == 1,
              "applied=" + std::to_string(runtime.telemetry().commandsApplied) + " seeks=" +
                  std::to_string(runtime.telemetry().seeks));
    sleepMs(200);
    const Ps4AudioClockState clk = runtime.clockState();
    Ps4AudioTelemetry t = runtime.telemetry();
    const double maxTime =
        12.5 + static_cast<double>(t.framesRendered) / static_cast<double>(kSmokeSampleRate) + 1e-6;
    const bool baseOk = clk.baseSeconds == 12.5 && clk.mediaTimeSeconds > 12.5 &&
                        clk.mediaTimeSeconds <= maxTime && clk.sampleRate == kSmokeSampleRate;
    chk.check("clock_seek_base_and_time", baseOk,
              "base_seconds=" + std::to_string(clk.baseSeconds) + " media_time_seconds=" +
                  std::to_string(clk.mediaTimeSeconds) + " max_time=" + std::to_string(maxTime));
    chk.check("clock_running_playing",
              clk.running && clk.playing && clk.mediaFrames > 0 && clk.submittedFrames > 0 &&
                  clk.mediaFrames == t.framesRendered && clk.submittedFrames == t.framesSubmitted,
              std::string("running=") + (clk.running ? "1" : "0") + " playing=" +
                  (clk.playing ? "1" : "0") + " media_frames=" + std::to_string(clk.mediaFrames));
    if (log != nullptr) {
      std::fprintf(log,
                   "audio_smoke: clock seek base_seconds=%.6f media_time_seconds=%.6f media_frames=%llu\n",
                   clk.baseSeconds, clk.mediaTimeSeconds,
                   static_cast<unsigned long long>(clk.mediaFrames));
    }
  }

  // ---- Pause: silence blocks, frozen frames/clock/observer ------------------
  uint64_t framesAtPause = 0;
  uint64_t obsFramesAtPause = 0;
  uint64_t obsBlocksAtPause = 0;
  {
    const bool enq = runtime.enqueueCommand(makePauseCommand());
    chk.check("cmd_pause_enqueued", enq);
    const bool applied = enq && waitPs4(
        [&] {
          const Ps4AudioTelemetry t = runtime.telemetry();
          return t.commandsEnqueued >= 2 && t.commandsApplied >= 2 && t.paused && t.pauses == 1;
        },
        1500);
    chk.check("pause_applied", applied);
    if (applied) {
      const Ps4AudioTelemetry tPause = runtime.telemetry();
      framesAtPause = tPause.framesRendered;
      obsFramesAtPause = probe.frames.load(std::memory_order_relaxed);
      obsBlocksAtPause = probe.blocks.load(std::memory_order_relaxed);
      const uint64_t pausedBlocks0 = tPause.pausedBlocks;
      const uint64_t callbacks0 = tPause.callbacks;
      sleepMs(250);
      const Ps4AudioTelemetry tPause2 = runtime.telemetry();
      const uint64_t obsFrames2 = probe.frames.load(std::memory_order_relaxed);
      const uint64_t obsBlocks2 = probe.blocks.load(std::memory_order_relaxed);
      chk.check("pause_frames_frozen",
                tPause2.framesRendered == framesAtPause && tPause2.callbacks == callbacks0 &&
                    tPause2.pausedBlocks > pausedBlocks0,
                "frames_before=" + std::to_string(framesAtPause) + " frames_after=" +
                    std::to_string(tPause2.framesRendered) + " paused_blocks_before=" +
                    std::to_string(pausedBlocks0) + " paused_blocks_after=" +
                    std::to_string(tPause2.pausedBlocks));
      chk.check("pause_observer_frozen",
                obsFrames2 == obsFramesAtPause && obsBlocks2 == obsBlocksAtPause,
                "obs_frames_before=" + std::to_string(obsFramesAtPause) + " obs_frames_after=" +
                    std::to_string(obsFrames2));
      const Ps4AudioClockState clkPaused = runtime.clockState();
      chk.check("pause_clock_not_playing",
                tPause2.paused && tPause2.running && !tPause2.clockPlaying && clkPaused.running &&
                    !clkPaused.playing && clkPaused.mediaFrames == framesAtPause && tPause2.pauses == 1,
                std::string("paused=") + (tPause2.paused ? "1" : "0") + " clock_playing=" +
                    (clkPaused.playing ? "1" : "0"));
    }
  }

  // ---- Resume ---------------------------------------------------------------
  {
    const bool enq = runtime.enqueueCommand(makeResumeCommand());
    chk.check("cmd_resume_enqueued", enq);
    const bool applied = enq && waitPs4(
        [&] {
          const Ps4AudioTelemetry t = runtime.telemetry();
          return t.commandsEnqueued >= 3 && t.commandsApplied >= 3 && !t.paused && t.resumes == 1;
        },
        1500);
    chk.check("resume_applied", applied);
    sleepMs(200);
    const Ps4AudioTelemetry t = runtime.telemetry();
    const uint64_t obs = probe.frames.load(std::memory_order_relaxed);
    chk.check("resume_advances",
              applied && t.framesRendered > framesAtPause && obs > obsFramesAtPause &&
                  t.pausedBlocks > 0,
              "frames=" + std::to_string(t.framesRendered) + " frames_at_pause=" +
                  std::to_string(framesAtPause) + " obs_frames=" + std::to_string(obs));
  }

  // ---- BGM bus mute / unmute via command ring -------------------------------
  {
    const bool muteEnq = runtime.enqueueCommand(makeBusMutedCommand(BusId::BGM, true));
    chk.check("cmd_bus_mute_enqueued", muteEnq);
    const bool muteApplied = muteEnq && waitApplied(4, 1500);
    chk.check("cmd_bus_mute_applied", muteApplied);
    sleepMs(100);
    const bool unmuteEnq = runtime.enqueueCommand(makeBusMutedCommand(BusId::BGM, false));
    chk.check("cmd_bus_unmute_enqueued", unmuteEnq);
    const bool unmuteApplied = unmuteEnq && waitApplied(5, 1500);
    chk.check("cmd_bus_unmute_applied", unmuteApplied);
  }

  // ---- BGM bus gain change / restore via command ring -----------------------
  {
    const bool gainEnq = runtime.enqueueCommand(makeBusGainCommand(BusId::BGM, 0.5f));
    chk.check("cmd_bus_gain_enqueued", gainEnq);
    const bool gainApplied = gainEnq && waitApplied(6, 1500);
    chk.check("cmd_bus_gain_applied", gainApplied);
    sleepMs(100);
    const bool restoreEnq = runtime.enqueueCommand(makeBusGainCommand(BusId::BGM, 1.0f));
    chk.check("cmd_bus_gain_restore_enqueued", restoreEnq);
    const bool restoreApplied = restoreEnq && waitApplied(7, 1500);
    chk.check("cmd_bus_gain_restore_applied", restoreApplied);
  }

  // ---- Software output gain (immediate atomics) -----------------------------
  {
    const uint64_t framesBefore = runtime.telemetry().framesRendered;
    const bool setOk = runtime.setOutputGain(1.25f);
    chk.check("output_gain_set", setOk && runtime.outputGain() == 1.25f,
              "output_gain=" + std::to_string(runtime.outputGain()));
    const bool nanRejected = runtime.setOutputGain(std::numeric_limits<float>::quiet_NaN());
    chk.check("output_gain_nan_rejected", !nanRejected && runtime.outputGain() == 1.25f,
              "output_gain=" + std::to_string(runtime.outputGain()));
    sleepMs(100);
    const Ps4AudioTelemetry t = runtime.telemetry();
    chk.check("output_gain_telemetry",
              t.outputGain == 1.25f && t.framesRendered > framesBefore && !t.muted,
              "output_gain=" + std::to_string(t.outputGain));
    const bool restored = runtime.setOutputGain(1.0f);
    chk.check("output_gain_restore", restored && runtime.outputGain() == 1.0f,
              "output_gain=" + std::to_string(runtime.outputGain()));
  }

  // ---- Software mute (exact-zero blocks while the clock keeps advancing) ----
  {
    const uint64_t framesBefore = runtime.telemetry().framesRendered;
    runtime.setMuted(true);
    sleepMs(150);
    const Ps4AudioTelemetry tMuted = runtime.telemetry();
    chk.check("software_mute_telemetry",
              tMuted.muted && tMuted.clockPlaying &&
                  tMuted.framesRendered >= framesBefore + 2 * kSmokeBlockFrames,
              std::string("muted=") + (tMuted.muted ? "1" : "0") + " frames_before=" +
                  std::to_string(framesBefore) + " frames_after=" +
                  std::to_string(tMuted.framesRendered));
    runtime.setMuted(false);
    sleepMs(100);
    const Ps4AudioTelemetry tUnmuted = runtime.telemetry();
    chk.check("software_mute_released", !tUnmuted.muted && tUnmuted.deviceErrors == 0,
              std::string("muted=") + (tUnmuted.muted ? "1" : "0"));
  }

  // ---- Hardware port volume (sceAudioOutSetVolume) --------------------------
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

  // ---- StopAllVoices: BGM fade-out, SE/voice immediate, then silence --------
  {
    const bool enq = runtime.enqueueCommand(makeStopAllVoicesCommand());
    chk.check("cmd_stop_all_enqueued", enq);
    const bool applied = enq && waitApplied(kPs4ExpectedCommands, 1500);
    chk.check("cmd_stop_all_applied", applied,
              "applied=" + std::to_string(runtime.telemetry().commandsApplied) + " enqueued=" +
                  std::to_string(runtime.telemetry().commandsEnqueued));
    sleepMs(1000);  // 400 ms BGM crossfade + duck release 250 ms + margin
    const Ps4AudioTelemetry tRunning = runtime.telemetry();
    chk.check("ps4_commands_drained",
              tRunning.commandsEnqueued == kPs4ExpectedCommands &&
                  tRunning.commandsApplied == kPs4ExpectedCommands &&
                  tRunning.commandsDropped == 0 && tRunning.commandsPending == 0 &&
                  tRunning.commandMaxDepth >= 1 && tRunning.pauses == 1 &&
                  tRunning.resumes == 1 && tRunning.seeks == 1,
              "enqueued=" + std::to_string(tRunning.commandsEnqueued) + " applied=" +
                  std::to_string(tRunning.commandsApplied) + " dropped=" +
                  std::to_string(tRunning.commandsDropped) + " max_depth=" +
                  std::to_string(tRunning.commandMaxDepth));
    sleepMs(150);
  }

  // ---- Stop, drain and close the real port ----------------------------------
  const Ps4AudioTelemetry tBeforeStop = runtime.telemetry();
  runtime.stop();
  const Ps4AudioTelemetry tStopped = runtime.telemetry();
  const Ps4AudioClockState clkFinal = runtime.clockState();
  const uint64_t probeFramesStopped = probe.frames.load(std::memory_order_relaxed);
  const uint64_t probeBlocksStopped = probe.blocks.load(std::memory_order_relaxed);
  const uint32_t probeRate = probe.lastSampleRate.load(std::memory_order_relaxed);
  const uint64_t probeFirstBlock = probe.firstBlockFrames.load(std::memory_order_relaxed);
  runtime.close();
  const Ps4AudioTelemetry tClosed = runtime.telemetry();

  chk.check("telemetry_stopped_state",
            tStopped.open && !tStopped.running && !tStopped.paused && !tStopped.muted &&
                tStopped.deviceHandle >= 0 && tStopped.outputGain == 1.0f &&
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
                tStopped.blocksSubmitted + 1 >= tStopped.callbacks + tStopped.pausedBlocks &&
                tBeforeStop.framesSubmitted <= tStopped.framesSubmitted,
            "callbacks=" + std::to_string(tStopped.callbacks) + " paused_blocks=" +
                std::to_string(tStopped.pausedBlocks) + " blocks_submitted=" +
                std::to_string(tStopped.blocksSubmitted) + " frames_rendered=" +
                std::to_string(tStopped.framesRendered) + " frames_submitted=" +
                std::to_string(tStopped.framesSubmitted));
  chk.check("telemetry_error_counters",
            tStopped.deviceErrors == 0 && tStopped.lastDeviceError == 0,
            "device_errors=" + std::to_string(tStopped.deviceErrors) + " last_error=" +
                std::to_string(tStopped.lastDeviceError));
  chk.check("telemetry_command_counters",
            tStopped.commandsEnqueued == kPs4ExpectedCommands &&
                tStopped.commandsApplied == kPs4ExpectedCommands &&
                tStopped.commandsDropped == 0 && tStopped.commandsPending == 0 &&
                tStopped.commandMaxDepth >= 1 && tStopped.pauses == 1 && tStopped.resumes == 1 &&
                tStopped.seeks == 1,
            "enqueued=" + std::to_string(tStopped.commandsEnqueued) + " applied=" +
                std::to_string(tStopped.commandsApplied) + " dropped=" +
                std::to_string(tStopped.commandsDropped) + " max_depth=" +
                std::to_string(tStopped.commandMaxDepth));
  // framesSubmitted counts every block accepted by the device: non-paused
  // media blocks plus paused silence blocks (minus at most the in-flight block
  // aborted by stop()).
  chk.check("ps4_output_submitted",
            tStopped.framesSubmitted > 0 && tStopped.blocksSubmitted > 0 &&
                tStopped.framesSubmitted == tStopped.blocksSubmitted * kSmokeBlockFrames &&
                tStopped.framesSubmitted <=
                    (tStopped.callbacks + tStopped.pausedBlocks) * kSmokeBlockFrames &&
                tStopped.framesSubmitted + kSmokeBlockFrames >=
                    (tStopped.callbacks + tStopped.pausedBlocks) * kSmokeBlockFrames,
            "frames_submitted=" + std::to_string(tStopped.framesSubmitted) + " blocks_submitted=" +
                std::to_string(tStopped.blocksSubmitted) + " callbacks=" +
                std::to_string(tStopped.callbacks) + " paused_blocks=" +
                std::to_string(tStopped.pausedBlocks));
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
                clkFinal.submittedFrames == tStopped.framesSubmitted,
            std::string("running=") + (clkFinal.running ? "1" : "0") + " base=" +
                std::to_string(clkFinal.baseSeconds) + " media_frames=" +
                std::to_string(clkFinal.mediaFrames) + " frames_rendered=" +
                std::to_string(tStopped.framesRendered));
  chk.check("runtime_closed",
            !tClosed.open && !tClosed.running && tClosed.deviceHandle == -1,
            std::string("open=") + (tClosed.open ? "1" : "0") + " running=" +
                (tClosed.running ? "1" : "0") + " handle=" + std::to_string(tClosed.deviceHandle));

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
                std::to_string(st.seFinished) + " stopped=" + std::to_string(st.seStopped));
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
            std::string("bgm_muted=") + (controller.busMuted(BusId::BGM) ? "1" : "0") +
                " master_muted=" + (controller.busMuted(BusId::Master) ? "1" : "0") +
                " duck_factor=" + std::to_string(controller.duckFactor()));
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
  chk.check("voice_promotion_events",
            ev.primaryStartedSeen && ev.primaryFinishedSeen && ev.queuedStartedSeen &&
                ev.queuedFinishedSeen && ev.queuedEventSeen && ev.primaryStartedFrame == 0 &&
                ev.queuedEventFrame == 0 && ev.queuedStartedFrame >= ev.primaryFinishedFrame &&
                ev.primaryFinishedFrame > 0,
            "primary_start=" + std::to_string(ev.primaryStartedFrame) + " primary_finish=" +
                std::to_string(ev.primaryFinishedFrame) + " queued_start=" +
                std::to_string(ev.queuedStartedFrame) + " queued_finish=" +
                std::to_string(ev.queuedFinishedFrame));
  chk.check("provider_real_loads",
            provider.validatedFrames() == kExpectedValidatedFrames &&
                provider.uniqueClipsLoaded() == 5 && provider.wavReads() == 5 &&
                provider.streamOpens() == 1 && provider.clipFailures() == 0,
            "validated_frames=" + std::to_string(provider.validatedFrames()) +
                " unique_clips=" + std::to_string(provider.uniqueClipsLoaded()) + " wav_reads=" +
                std::to_string(provider.wavReads()) + " stream_opens=" +
                std::to_string(provider.streamOpens()) + " failures=" +
                std::to_string(provider.clipFailures()) + " last_error=" + provider.lastError());

  if (log != nullptr) {
    std::fprintf(log,
                 "audio_smoke: runtime blocks_submitted=%llu frames_submitted=%llu callbacks=%llu "
                 "paused_blocks=%llu frames_rendered=%llu device_errors=%llu\n",
                 static_cast<unsigned long long>(tStopped.blocksSubmitted),
                 static_cast<unsigned long long>(tStopped.framesSubmitted),
                 static_cast<unsigned long long>(tStopped.callbacks),
                 static_cast<unsigned long long>(tStopped.pausedBlocks),
                 static_cast<unsigned long long>(tStopped.framesRendered),
                 static_cast<unsigned long long>(tStopped.deviceErrors));
    std::fprintf(log,
                 "audio_smoke: telemetry commands_enqueued=%llu commands_applied=%llu "
                 "commands_dropped=%llu command_max_depth=%llu pauses=%llu resumes=%llu seeks=%llu\n",
                 static_cast<unsigned long long>(tStopped.commandsEnqueued),
                 static_cast<unsigned long long>(tStopped.commandsApplied),
                 static_cast<unsigned long long>(tStopped.commandsDropped),
                 static_cast<unsigned long long>(tStopped.commandMaxDepth),
                 static_cast<unsigned long long>(tStopped.pauses),
                 static_cast<unsigned long long>(tStopped.resumes),
                 static_cast<unsigned long long>(tStopped.seeks));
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

  return finish();
}

}  // namespace dg::audio::smoke

#endif  // __ORBIS__
