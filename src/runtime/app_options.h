// r11 unified host runtime app shell - command-line contract.
//
// Separate from dg::core::parse_cli() because the runtime shell owns a larger
// option surface than the generic core launcher while keeping the same core
// flags (--help, --version, --self-test, logging and telemetry switches) with
// identical spellings.
#pragma once

#include <cstdint>
#include <string>
#include <vector>

namespace dg::app {

enum class AppAction {
  Run = 0,
  ShowHelp = 1,
  ShowVersion = 2,
  SelfTest = 3,
  VerifyReplayGolden = 4,
};

enum class AppBackend {
  Software = 0,
  Null = 1,
};

struct AppOptions {
  AppAction action = AppAction::Run;

  // Deterministic simulation contract.
  std::uint64_t ticks = 120;
  double fixed_dt = 1.0 / 60.0;
  std::string script_path;
  std::string trace_path;
  std::string jsonl_trace_path;    // emit dg-parity-trace-v1 JSONL trace
  std::string scenario = "adhoc";  // parity trace scenario label
  std::uint64_t seed = 0;          // parity RNG probe seed (not gameplay RNG yet)
  std::uint64_t rng_probe = 0;     // emit N seeded probe draws (schema/plumbing test)
  std::string golden_path;         // emit canonical golden key=value file
  std::string verify_golden_path;  // compare this run against a golden file

  // Data / module integration.
  std::string data_root;   // localization + replay golden data root (empty => autodetect)
  std::string assets_dir;  // AssetRegistry root (manifest.json + packs + loose files)
  std::string manifest_name = "manifest.json";
  bool strict_assets = false;
  std::string asset_probe;  // optional AssetRegistry entry id to load and hash
  std::string save_dir;     // BCS save root override (SystemData.sav etc.; empty => in-memory store)
  std::string cache_dir;    // legacy option accepted with --save-dir (unused by BCS store)
  std::string config_dir;   // GameUserSettings.ini directory override (recovered BCS settings)
  std::string local_app_data;  // recovered host LOCALAPPDATA root for BCS paths (enables disk mode)
  std::string audio_manifest;  // audio cue manifest override (default <data-root>/data/audio/audio_cue_manifest.json)
  std::string audio_assets;    // converted PCM root (<asset_id>.wav) for CueAssetProvider
  std::string video_manifest;  // optional r21 prepared movies manifest to validate
  std::string video_root;      // optional /app0 payload root for --video-manifest

  // Presenter / rendering.
  AppBackend backend = AppBackend::Software;
  std::uint32_t width = 320;
  std::uint32_t height = 180;
  std::string framebuffer_path;  // final framebuffer screenshot (.ppm/.png, software backend)
  bool windowed = false;
  std::string window_title = "Drunken Goddess Reflux";
  // Real TrueType/OpenType faces for the app shell text renderer:
  // --font FILE[#FACE_INDEX] (repeatable). Empty => host system fonts.
  std::vector<std::string> fonts;

  // BootFlow switches.
  bool skip_splash = false;
  bool replay_boot_flow = false;
  bool skip_boot_flow = false;  // seed in-memory save (has_played_boot_flow + language)
  std::string system_language;

  // Replay golden verification (--verify-replay-golden[=ENTRY]).
  std::string replay_golden_entry;
  std::string replay_golden_manifest;

  // Runtime DGRP v1 record/replay wiring (record raw input frames and replay
  // them through the same recovered input/cue runtime; verified by the trace
  // digest stored in header.expected_trace_hash).
  std::string record_replay_path;  // --record-replay <file.dgrp|.json>
  std::string replay_path;         // --replay <file.dgrp|.json>

  // Core-compatible logging / telemetry switches.
  std::string log_level = "info";
  std::string log_file;
  bool telemetry_enabled = true;
  std::string telemetry_file;
  bool verbose = false;

  // p81 performance harness: emit PERF_* records through the runtime telemetry
  // stream (frame stage breakdown, draw counters, memory/load summary).
  bool perf_enabled = false;
};

struct AppParseResult {
  bool ok = false;
  AppOptions options;
  std::string error;
};

AppParseResult parse_app_options(const std::vector<std::string>& args);
AppParseResult parse_app_options(int argc, const char* const* argv);
std::string app_usage_text(const std::string& program_name);
const char* app_action_name(AppAction action);
const char* app_backend_name(AppBackend backend);

// Default repo/data root used when --data-root is empty:
//   1. current working directory when it contains data/localization/index.json
//   2. the compiled repository root (DG_RUNTIME_REPO_ROOT) when it contains
//      data/localization/index.json
//   3. empty string (runtime falls back to memory localization bindings)
std::string resolve_default_data_root();

}  // namespace dg::app
