// dg_audio_smoke - PS4 audio session smoke test (task p26, wave 5).
//
// Device mode (default): mounts the synthetic fixture registry or the real
// uniform720 bundle audio packs (degrade_on_pack_failure=true), initializes a
// Ps4AudioSession (AudioService + Ps4AudioRuntime + AudioMasterClock), enqueues
// a cue sequence, starts the runtime audio thread (PS4: real OpenOrbis
// sceAudioOut path; host: blocking FakePs4AudioOutDevice), pumps N device
// blocks, verifies non-silent PCM on host, and emits device_run markers:
//   audio: open=true running=true sampleRate=48000 channels=2 deviceErrors=0 ...
//   cleanup: RESULT PASS audio_closed=1 audio_stopped=1 ...
// Failure paths emit `audio: RESULT FAIL reason=...`.
//
// Offline mode (--offline): renders the same cue sequence through
// Ps4AudioSession::renderOffline() on the calling thread with no device and no
// `audio:`/`cleanup:` device markers (so it can never satisfy console device
// gates by accident); emits `audio_smoke:` lines only.

#include "dg/audio/ps4_audio_out_backend.hpp"
#include "dg/audio/ps4_audio_session.hpp"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <memory>
#include <sstream>
#include <string>
#include <thread>
#include <vector>

#ifdef DG_AUDIO_SESSION_FIXTURE_DIR
static const char* const kDefaultFixtureDir = DG_AUDIO_SESSION_FIXTURE_DIR;
#else
static const char* const kDefaultFixtureDir = "build/src/audio_session/audio_service_fixture";
#endif
#ifdef DG_AUDIO_CUE_MANIFEST_PATH
static const char* const kDefaultCueManifest = DG_AUDIO_CUE_MANIFEST_PATH;
#else
static const char* const kDefaultCueManifest = "data/audio/audio_cue_manifest.json";
#endif
#ifdef DG_AUDIO_CATALOG_PATH
static const char* const kDefaultCatalog = DG_AUDIO_CATALOG_PATH;
#else
static const char* const kDefaultCatalog = "data/audio/audio_catalog.json";
#endif

namespace {

using namespace dg::audio;

class Logger {
 public:
  bool open(const std::string& path) {
    if (path.empty()) return true;
    file_.open(path, std::ios::binary | std::ios::trunc);
    return file_.is_open();
  }

  void line(const std::string& text) {
    std::cout << text << "\n";
    if (file_.is_open()) {
      file_ << text << "\n";
      file_.flush();
    }
  }

 private:
  std::ofstream file_;
};

struct SmokeOptions {
  std::string fixture_dir;
  std::string bundle_dir;
  std::string cue_manifest_path;
  std::string cue_catalog_path;
  std::string log_file;
  bool offline = false;
  size_t blocks = 0;  // 0 -> mode default
  size_t block_frames = 1024;
};

const char* platformName() noexcept {
#if defined(__ORBIS__)
  return "ps4-orbis";
#elif defined(_WIN32)
  return "windows-host";
#else
  return "host";
#endif
}

std::string oneLine(std::string text) {
  for (char& ch : text) {
    if (ch == '\n' || ch == '\r' || ch == '\t') ch = ' ';
  }
  if (text.size() > 400) text.resize(400);
  return text;
}

std::string sequenceSummary(const std::string& tag, const CueSequenceReport& report,
                            size_t results_ok, size_t results_failed) {
  std::ostringstream os;
  os << "audio_smoke: " << tag << " cues=" << report.total_cues
     << " sc=" << report.sc_cues << " cs=" << report.cs_cues
     << " unknown=" << report.unknown_cues
     << " candidates=" << report.total_candidates
     << " planned=" << report.total_planned
     << " requested=" << report.total_requested
     << " rejected=" << report.total_rejected
     << " results_ok=" << results_ok << " results_failed=" << results_failed
     << " bgm=" << report.by_channel[1] << " se=" << report.by_channel[2]
     << " me=" << report.by_channel[3] << " voice=" << report.by_channel[4];
  return os.str();
}

std::vector<std::string> fixtureSequence() {
  return {"SC_ClickButton", "SC_LoopBgm", "SC_ClickVariants", "SC_Me",
          "CS_MixedEvent"};
}

std::vector<std::string> bundleSequence() {
  return {"SC_MainGame_Board_Count_Down", "SC_MainGame_Serach_FootStep",
          "CS_Trick_MadnessBell",        "SC_bgm010_Once",
          "CS_Battle_Draw",              "CS_Battle_Lose"};
}

struct ResultsTally {
  size_t seen = 0;
  size_t ok = 0;
  size_t failed = 0;
};

ResultsTally drainResults(Ps4AudioSession& session) {
  ResultsTally tally;
  AudioCommandResult result;
  while (session.service().pollResult(result)) {
    ++tally.seen;
    if (result.ok) {
      ++tally.ok;
    } else {
      ++tally.failed;
    }
  }
  return tally;
}

int runOffline(Ps4AudioSession& session, const SmokeOptions& options,
               const std::vector<std::string>& sequence, Logger& log) {
  const size_t blocks = options.blocks == 0 ? 64 : options.blocks;
  const size_t frames = 256;
  const CueSequenceReport report = session.playCues(sequence);
  log.line("audio_smoke: queued " + std::to_string(report.total_requested) +
           " offline requests=" + std::to_string(sequence.size()));

  std::vector<float> capture(blocks * frames * 2, 0.0f);
  std::vector<float> block(frames * 2, 0.0f);
  for (size_t b = 0; b < blocks; ++b) {
    session.renderOffline(block.data(), frames);
    std::copy(block.begin(), block.end(), capture.begin() + b * frames * 2);
  }
  const ResultsTally tally = drainResults(session);

  size_t nonzeroFrames = 0;
  double peak = 0.0;
  for (size_t f = 0; f < blocks * frames; ++f) {
    const double l = std::fabs(static_cast<double>(capture[f * 2]));
    const double r = std::fabs(static_cast<double>(capture[f * 2 + 1]));
    if (l > 0.0 || r > 0.0) ++nonzeroFrames;
    peak = std::max(peak, std::max(l, r));
  }
  std::ostringstream metrics;
  metrics << "audio_smoke: offline blocks=" << blocks << " frames=" << blocks * frames
          << " nonzero_frames=" << nonzeroFrames << " peak=" << peak;
  log.line(metrics.str());
  log.line(sequenceSummary("sequence", report, tally.ok, tally.failed));

  const bool ok = report.total_requested > 0 && report.total_rejected == 0 &&
                  tally.seen == report.total_requested && tally.failed == 0 &&
                  nonzeroFrames > 0;
  log.line(std::string("audio_smoke: RESULT ") + (ok ? "PASS" : "FAIL") +
           " mode=offline requested=" + std::to_string(report.total_requested) +
           " results_ok=" + std::to_string(tally.ok) +
           " results_failed=" + std::to_string(tally.failed) +
           " nonzero_frames=" + std::to_string(nonzeroFrames));
  return ok ? 0 : 1;
}

#if !defined(__ORBIS__)
int runDeviceHost(Ps4AudioSession& session, const SmokeOptions& options,
                  const std::vector<std::string>& sequence, Logger& log) {
  const size_t blocks = options.blocks == 0 ? 32 : options.blocks;
  const size_t blockFrames = session.runtime().backend().blockFrames();
  const CueSequenceReport report = session.playCues(sequence);
  log.line("audio_smoke: queued " + std::to_string(report.total_requested) +
           " device requests=" + std::to_string(sequence.size()));

  std::string error;
  if (!session.start(&error)) {
    log.line("audio_smoke: start_error " + oneLine(error));
    log.line(formatAudioFailureMarker("start_failed"));
    return 1;
  }
  log.line("audio_smoke: started platform=" + std::string(platformName()) +
           " device=fake_ps4_audio_out blocking=1 blockFrames=" +
           std::to_string(blockFrames) + " targetBlocks=" + std::to_string(blocks));

  FakePs4AudioOutDevice& fake = session.runtime().backend().fakeDevice();
  std::vector<int16_t> captured;
  captured.reserve(blocks * blockFrames * 2);
  std::vector<int16_t> block(blockFrames * 2, 0);
  size_t consumedBlocks = 0;
  const auto deadline =
      std::chrono::steady_clock::now() + std::chrono::milliseconds(15000);
  while (consumedBlocks < blocks && std::chrono::steady_clock::now() < deadline) {
    if (!fake.waitForQueuedBlocks(1, 50)) continue;
    std::fill(block.begin(), block.end(), static_cast<int16_t>(0));
    const size_t got = fake.consumeFrames(block.data(), blockFrames);
    if (got == 0) continue;
    captured.insert(captured.end(), block.begin(), block.end());
    ++consumedBlocks;
  }

  size_t nonzeroFrames = 0;
  int peak = 0;
  for (size_t f = 0; f < captured.size() / 2; ++f) {
    const int l = std::abs(static_cast<int>(captured[f * 2]));
    const int r = std::abs(static_cast<int>(captured[f * 2 + 1]));
    if (l > 0 || r > 0) ++nonzeroFrames;
    peak = std::max(peak, std::max(l, r));
  }
  const ResultsTally tally = drainResults(session);
  const Ps4AudioTelemetry telemetry = session.runtimeTelemetry();

  // Only formatAudioDeviceMarker() emits the canonical "deviceErrors=" token;
  // the metrics line below uses device_errors= so device_run.py rules cannot
  // match a non-canonical line by accident.
  log.line(sequenceSummary("sequence", report, tally.ok, tally.failed));

  (void)session.updateClock();
  const AudioDeviceMarker marker = session.makeDeviceMarker();
  const bool markerOk = audioDeviceMarkerPassed(marker);
  const bool audioOk = markerOk && telemetry.framesRendered > 0 &&
                       marker.playOk > 0 && marker.playFailures == 0 &&
                       nonzeroFrames > 0;
  std::ostringstream capLine;
  capLine << "audio_smoke: device block_metrics captured_blocks=" << consumedBlocks
          << " captured_frames=" << captured.size() / 2
          << " nonzero_frames=" << nonzeroFrames << " peak=" << peak
          << " rendered_frames=" << telemetry.framesRendered
          << " submitted_frames=" << telemetry.framesSubmitted
          << " callbacks=" << telemetry.callbacks
          << " device_errors=" << telemetry.deviceErrors;
  log.line(capLine.str());
  if (audioOk) {
    log.line(formatAudioDeviceMarker(marker));
  } else {
    const char* reason = !markerOk ? "device_marker_not_passed"
                         : telemetry.framesRendered == 0 ? "no_frames_rendered"
                         : marker.playOk == 0           ? "no_play_ok"
                         : marker.playFailures != 0     ? "play_failures"
                                                        : "silent_output";
    log.line(formatAudioFailureMarker(reason));
  }

  session.stop();
  const bool stopped = !session.isRunning();
  session.close();
  const bool closed = !session.isOpen() && stopped;
  if (closed) {
    log.line(formatAudioCleanupMarker(true, "device_mode"));
  } else {
    log.line(formatAudioCleanupMarker(false, "device_mode"));
  }
  return (audioOk && closed) ? 0 : 1;
}
#else
int runDevicePs4(Ps4AudioSession& session, const SmokeOptions& options,
                 const std::vector<std::string>& sequence, Logger& log) {
  const size_t blocks = options.blocks == 0 ? 32 : options.blocks;
  const size_t blockFrames = session.runtime().backend().blockFrames();
  const CueSequenceReport report = session.playCues(sequence);
  log.line("audio_smoke: queued " + std::to_string(report.total_requested) +
           " device requests=" + std::to_string(sequence.size()));

  std::string error;
  if (!session.start(&error)) {
    log.line("audio_smoke: start_error " + oneLine(error));
    log.line(formatAudioFailureMarker("start_failed"));
    return 1;
  }
  log.line("audio_smoke: started platform=" + std::string(platformName()) +
           " device=sceAudioOut blockFrames=" + std::to_string(blockFrames) +
           " targetBlocks=" + std::to_string(blocks));

  const uint64_t targetFrames = static_cast<uint64_t>(blocks) * blockFrames;
  const bool rendered = session.waitForRenderedFrames(targetFrames, 15000);
  const ResultsTally tally = drainResults(session);
  const Ps4AudioTelemetry telemetry = session.runtimeTelemetry();

  log.line(sequenceSummary("sequence", report, tally.ok, tally.failed));
  std::ostringstream capLine;
  capLine << "audio_smoke: device block_metrics rendered_ok=" << (rendered ? 1 : 0)
          << " captured_blocks=0 captured_frames=0"
          << " rendered_frames=" << telemetry.framesRendered
          << " submitted_frames=" << telemetry.framesSubmitted
          << " callbacks=" << telemetry.callbacks
          << " device_errors=" << telemetry.deviceErrors;
  log.line(capLine.str());

  (void)session.updateClock();
  const AudioDeviceMarker marker = session.makeDeviceMarker();
  const bool markerOk = audioDeviceMarkerPassed(marker);
  const bool audioOk = markerOk && rendered && telemetry.framesRendered > 0 &&
                       marker.playOk > 0 && marker.playFailures == 0;
  if (audioOk) {
    log.line(formatAudioDeviceMarker(marker));
  } else {
    const char* reason = !rendered ? "render_timeout"
                         : !markerOk ? "device_marker_not_passed"
                         : telemetry.framesRendered == 0 ? "no_frames_rendered"
                         : marker.playOk == 0 ? "no_play_ok"
                                              : "play_failures";
    log.line(formatAudioFailureMarker(reason));
  }

  session.stop();
  const bool stopped = !session.isRunning();
  session.close();
  const bool closed = !session.isOpen() && stopped;
  log.line(formatAudioCleanupMarker(closed, closed ? "device_mode" : "device_close_failed"));
  return (audioOk && closed) ? 0 : 1;
}
#endif

void printUsage() {
  std::cout
      << "usage: dg_audio_smoke [--fixture-dir DIR | --bundle-dir DIR]\n"
      << "                      [--cue-manifest PATH] [--cue-catalog PATH]\n"
      << "                      [--offline] [--blocks N] [--block-frames N]\n"
      << "                      [--log-file PATH]\n"
      << "\n"
      << "  --fixture-dir DIR   synthetic r20 AudioService fixture directory\n"
      << "  --bundle-dir DIR    real uniform720 bundle root (audio packs only;\n"
      << "                      other packs degrade); uses --cue-manifest/--cue-catalog\n"
      << "  --offline           render on the calling thread, no device markers\n"
      << "  --blocks N          device blocks to pump (default 32; offline 64)\n"
      << "  --block-frames N    PS4 AudioOut grain size 256..2048 step 256 (default 1024)\n";
}

}  // namespace

int main(int argc, char** argv) {
  SmokeOptions options;
  bool fixture_given = false;
  for (int i = 1; i < argc; ++i) {
    const std::string arg = argv[i];
    auto need = [&](const char* name) -> const char* {
      if (i + 1 >= argc) {
        std::cout << "missing value for " << name << "\n";
        std::exit(2);
      }
      return argv[++i];
    };
    if (arg == "--fixture-dir") {
      options.fixture_dir = need("--fixture-dir");
      fixture_given = true;
    } else if (arg == "--bundle-dir") {
      options.bundle_dir = need("--bundle-dir");
    } else if (arg == "--cue-manifest") {
      options.cue_manifest_path = need("--cue-manifest");
    } else if (arg == "--cue-catalog") {
      options.cue_catalog_path = need("--cue-catalog");
    } else if (arg == "--log-file") {
      options.log_file = need("--log-file");
    } else if (arg == "--blocks") {
      options.blocks = static_cast<size_t>(std::strtoull(need("--blocks"), nullptr, 10));
    } else if (arg == "--block-frames") {
      options.block_frames =
          static_cast<size_t>(std::strtoull(need("--block-frames"), nullptr, 10));
    } else if (arg == "--offline") {
      options.offline = true;
    } else if (arg == "--help" || arg == "-h") {
      printUsage();
      return 0;
    } else {
      std::cout << "unknown argument: " << arg << "\n";
      printUsage();
      return 2;
    }
  }

  const bool bundle_mode = !options.bundle_dir.empty();
  if (!bundle_mode && !fixture_given) {
    options.fixture_dir = kDefaultFixtureDir;
  }
  if (!bundle_mode && options.fixture_dir.empty()) {
    std::cout << "no fixture directory or bundle directory given\n";
    return 2;
  }
  if (bundle_mode && fixture_given) {
    std::cout << "--fixture-dir and --bundle-dir are mutually exclusive\n";
    return 2;
  }
  if (options.block_frames < 256 || options.block_frames > 2048 ||
      (options.block_frames % 256) != 0) {
    std::cout << "--block-frames must be 256..2048 in steps of 256\n";
    return 2;
  }

  Logger log;
  if (!log.open(options.log_file)) {
    std::cout << "cannot open log file: " << options.log_file << "\n";
    return 2;
  }

  Ps4AudioSessionConfig config;
  config.runtime.backend.blockFrames = options.block_frames;
  config.runtime.backend.deviceQueueBlocks = 4;
  config.runtime.hostBlockingOutput = true;
  config.runtime.outputGain = 1.0f;
  config.enable_video_clock_bridge = true;

  std::vector<std::string> sequence;
  if (bundle_mode) {
    config.mount_options.asset_root = options.bundle_dir;
    config.mount_options.degrade_on_pack_failure = true;
    config.mount_options.verify_pack_sha256 = true;
    config.cue_manifest_path = options.cue_manifest_path.empty()
                                   ? std::string(kDefaultCueManifest)
                                   : options.cue_manifest_path;
    config.cue_catalog_path = options.cue_catalog_path.empty()
                                  ? std::string(kDefaultCatalog)
                                  : options.cue_catalog_path;
    sequence = bundleSequence();
    log.line("audio_smoke: mode=" + std::string(options.offline ? "offline" : "device") +
             " assets=bundle_uniform720 degrade_on_pack_failure=1");
  } else {
    const std::filesystem::path dir(options.fixture_dir);
    config.mount_options.asset_root = (dir / "assets").string();
    config.cue_manifest_path = (dir / "audio_cue_manifest.json").string();
    config.cue_catalog_path = (dir / "audio_catalog.json").string();
    sequence = fixtureSequence();
    log.line("audio_smoke: mode=" + std::string(options.offline ? "offline" : "device") +
             " assets=synthetic_fixture");
  }

  Ps4AudioSession session(std::move(config));
  std::string error;
  if (!session.init(&error)) {
    log.line("audio_smoke: init_error " + oneLine(error));
    if (!options.offline) log.line(formatAudioFailureMarker("init_failed"));
    log.line("audio_smoke: RESULT FAIL mode=" +
             std::string(options.offline ? "offline" : "device") + " stage=init");
    return 1;
  }

  if (options.offline) {
    const int rc = runOffline(session, options, sequence, log);
    session.shutdown();
    log.line("audio_smoke: cleanup closed=1 offline=1 shutdown=1");
    return rc;
  }

  if (!session.open(&error)) {
    log.line("audio_smoke: open_error " + oneLine(error));
    log.line(formatAudioFailureMarker("open_failed"));
    session.shutdown();
    log.line(formatAudioCleanupMarker(true, "open_failed"));
    return 1;
  }

  int rc = 1;
#if !defined(__ORBIS__)
  rc = runDeviceHost(session, options, sequence, log);
#else
  rc = runDevicePs4(session, options, sequence, log);
#endif
  // Cleanup marker was emitted after stop/close; now release the service and
  // (when owned) the mounted registry.
  session.shutdown();
  return rc;
}
