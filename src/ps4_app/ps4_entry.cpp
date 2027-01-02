// PS4 application entry point for Drunken Goddess Reflux (tasks s12/p29/p91/p92).
//
// Replaces src/main.cpp on DG_TARGET_PS4 builds. Host builds keep the
// original src/main.cpp executable and never compile this file.
//
// Wave-5 p91/p92: the entry constructs the real p28 RuntimeEngine over the
// recovered boot/UI/gameplay/story/persistence/asset/audio/input/video
// modules and drives the recovered full flow in order:
//   boot -> title -> menu -> bar -> search -> result -> pause -> settings ->
//   save_load
// Transitions are input-driven (p92 RuntimeEntryFlow): fresh logical action
// edges from the live DualShock 4 or ReplayRuntimeInput map onto the recovered
// transition methods; there is no auto-advance driver. Each presented GNM frame
// advances the engine once inside the presenter overlay callback and draws the
// active recovered UI screen through D04RenderSink; state transitions are
// recorded by RuntimeStateTelemetry bound to AppTelemetry so the telemetry log
// carries the real STATE / STATE_SUMMARY records. The old s12 RuntimeFacade
// shell (black frames, null overlay, silent failures) is gone: startup and
// asset errors stop the run with a non-zero exit code.
#include "ps4_app/runtime_facade.h"

#if !defined(DG_TARGET_PS4) || !DG_TARGET_PS4
#error "ps4_entry.cpp is compiled only for DG_TARGET_PS4 builds"
#endif

#include <cmath>
#include <cstdint>
#include <fstream>
#include <functional>
#include <iostream>
#include <memory>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "core/app_telemetry.h"
#include "core/cli.h"
#include "core/log.h"
#include "core/selftest.h"
#include "core/telemetry.h"
#include "core/version.h"
#include "input/input_manager.hpp"
#include "platform/fatal.h"
#include "platform/paths.h"
#include "platform/timer.h"
#include "ps4_app/crash_handler.h"
#include "ps4_app/device_markers.h"
#include "ps4_app/ps4_runtime_ports.h"
#include "ps4_app/runtime_engine.h"
#include "ps4_app/runtime_entry_flow.h"
#include "ps4_app/runtime_startup.h"
#include "ps4_app/runtime_state_telemetry.h"
#include "render/renderer.h"
#include "ui/d04_render_sink.h"

namespace {

constexpr const char* kDefaultRepoRoot = "/app0";
constexpr const char* kDefaultAssetRoot = "/app0/assets";
constexpr double kDefaultFrameSeconds = 1.0 / 60.0;
constexpr double kMaxFrameSeconds = 0.25;

std::vector<std::string> collect_arguments(int argc, char** argv) {
  std::vector<std::string> args;
  if (argc > 1) {
    args.reserve(static_cast<std::size_t>(argc - 1));
  }
  for (int i = 1; i < argc; ++i) {
    if (argv[i] != nullptr) {
      args.emplace_back(argv[i]);
    }
  }
  return args;
}

int run_self_test_mode() {
  const dg::core::SelfTestResult result = dg::core::run_self_tests(
      [](std::string_view name, bool passed, std::string_view detail) {
        std::cout << "  [" << (passed ? "PASS" : "FAIL") << "] " << name;
        if (!passed && !detail.empty()) {
          std::cout << " -- " << detail;
        }
        std::cout << '\n';
      });
  std::cout << "self-test " << (result.ok() ? "passed" : "failed") << ": "
            << result.passed << "/" << result.total() << " checks\n";
  return result.ok() ? 0 : 1;
}

// Runtime launch options owned by the PS4 entry (parsed before the shared core
// CLI so --replay/--save-root/--asset-root/--repo-root/--movies-manifest/
// --language/--crash-report-dir/--no-crash-handler work both before and after
// the core `--` separator).
struct LaunchOptions {
  std::string replay_path;
  std::string save_root;
  std::string asset_root;
  std::string repo_root = kDefaultRepoRoot;
  std::string movies_manifest_path;
  // Empty (default): no language pin; the recovered boot LanguageSelect keeps
  // its default highlight (original first-run behavior). Non-empty: navigate
  // to this boot language code and confirm it.
  std::string language;
  // Empty: /data/DrunkenGoddessReflux/crash (with /temp0 fallback).
  std::string crash_report_dir;
  bool no_crash_handler = false;
  std::vector<std::string> remaining_args;
  std::string error;
};

bool runtime_option_name(std::string_view name) {
  return name == "replay" || name == "save-root" || name == "asset-root" ||
         name == "repo-root" || name == "movies-manifest" ||
         name == "language" || name == "crash-report-dir";
}

bool assign_runtime_option(LaunchOptions& out, std::string_view name,
                           const std::string& value) {
  if (value.empty()) {
    out.error = "missing value for --" + std::string(name);
    return false;
  }
  if (name == "replay") {
    out.replay_path = value;
  } else if (name == "save-root") {
    out.save_root = value;
  } else if (name == "asset-root") {
    out.asset_root = value;
  } else if (name == "repo-root") {
    out.repo_root = value;
  } else if (name == "movies-manifest") {
    out.movies_manifest_path = value;
  } else if (name == "language") {
    out.language = value;
  } else if (name == "crash-report-dir") {
    out.crash_report_dir = value;
  } else {
    return false;
  }
  return true;
}

LaunchOptions parse_launch_options(const std::vector<std::string>& args) {
  LaunchOptions out;
  bool after_separator = false;
  for (std::size_t i = 0; i < args.size(); ++i) {
    const std::string& arg = args[i];
    if (!after_separator && arg == "--") {
      after_separator = true;
      out.remaining_args.push_back(arg);
      continue;
    }
    if (arg.rfind("--", 0) == 0 && arg.size() > 2) {
      const std::size_t equals = arg.find('=');
      const std::string name =
          arg.substr(2, equals == std::string::npos ? std::string::npos
                                                     : equals - 2);
      if (name == "no-crash-handler") {
        if (equals != std::string::npos) {
          out.error = "--no-crash-handler takes no value";
          return out;
        }
        out.no_crash_handler = true;
        continue;
      }
      if (runtime_option_name(name)) {
        std::string value;
        if (equals != std::string::npos) {
          value = arg.substr(equals + 1);
        } else if (i + 1 < args.size()) {
          value = args[++i];
        }
        if (!assign_runtime_option(out, name, value)) {
          return out;
        }
        continue;
      }
    }
    out.remaining_args.push_back(arg);
  }
  return out;
}

bool regular_file_exists(const std::string& path) {
  return !path.empty() && dg::platform::fileExists(path);
}

// Resolves the prepared movie manifest shipped by the packaging pipeline
// (assets/prepared_movies_manifest.json) while keeping an explicit override.
std::string resolve_movies_manifest(const LaunchOptions& launch,
                                    const std::string& asset_root) {
  if (!launch.movies_manifest_path.empty()) {
    return launch.movies_manifest_path;
  }
  const std::string candidates[] = {
      "/app0/movies/prepared_movies_manifest.json",
      asset_root + "/prepared_movies_manifest.json",
      "/app0/prepared_movies_manifest.json",
      launch.repo_root + "/analysis/video/prepared_movies_manifest.json",
  };
  for (const std::string& candidate : candidates) {
    if (regular_file_exists(candidate)) {
      return candidate;
    }
  }
  return {};
}

// Bridges the PS4 ports presenter callback, the real RuntimeEngine and the
// GNM D04RenderSink over a single frame lifecycle (p92 input-driven flow):
//   ports overlay callback -> input transitions -> engine.tick(dt)
//     -> engine overlay callback -> renderOverlay(D04RenderSink).
struct RuntimeEntryBridge {
  dg::ps4app::RuntimeEngine* engine = nullptr;
  dg::render::Renderer* renderer = nullptr;
  dg::render::Renderer* sink_renderer = nullptr;
  std::unique_ptr<dg::ui::D04RenderSink> sink;
  const dg::input::FrameState* input_state = nullptr;
  std::uint64_t last_tick_nanos = 0;
  bool exit_requested = false;
  std::string overlay_error;
  std::string last_error;

  void resetOverlay() {
    sink.reset();
    sink_renderer = nullptr;
    renderer = nullptr;
  }

  // Invoked by RuntimeEngine::tick through RuntimeEngineConfig::overlay_callback
  // while the GNM frame is open (between beginFrame and endFrame).
  void drawEngineOverlay() {
    if (engine == nullptr) {
      overlay_error = "runtime engine unavailable for overlay";
      return;
    }
    if (renderer == nullptr) {
      overlay_error = "renderer unavailable for overlay";
      return;
    }
    if (!sink || sink_renderer != renderer) {
      sink.reset();
      sink = std::make_unique<dg::ui::D04RenderSink>(*renderer);
      sink_renderer = renderer;
    }
    if (!sink->ready()) {
      overlay_error = "D04RenderSink not ready: " + sink->last_error();
      return;
    }
    std::string render_error;
    if (!engine->renderOverlay(*sink, &render_error)) {
      overlay_error =
          render_error.empty() ? "UI overlay render failed" : render_error;
    }
  }

  // Invoked by Ps4RuntimePorts inside every presented GNM frame.
  bool handlePortsOverlay(dg::render::Renderer& active_renderer,
                          std::string* error) {
    if (engine == nullptr || !engine->running()) {
      last_error = "runtime engine is not running";
      if (error != nullptr) {
        *error = last_error;
      }
      return false;
    }
    if (input_state != nullptr) {
      std::string flow_error;
      if (!dg::ps4app::dispatchEntryFlowInput(*engine, *input_state,
                                              &exit_requested, &flow_error)) {
        last_error =
            flow_error.empty() ? "runtime entry flow failed" : flow_error;
        if (error != nullptr) {
          *error = last_error;
        }
        return false;
      }
    }

    renderer = &active_renderer;
    const std::uint64_t now = dg::platform::monotonicNanos();
    double dt = kDefaultFrameSeconds;
    if (last_tick_nanos != 0 && now >= last_tick_nanos) {
      dt = static_cast<double>(now - last_tick_nanos) / 1000000000.0;
      if (!std::isfinite(dt) || dt < 0.0) {
        dt = 0.0;
      } else if (dt > kMaxFrameSeconds) {
        dt = kMaxFrameSeconds;
      }
    }
    last_tick_nanos = now;

    overlay_error.clear();
    if (!engine->tick(dt)) {
      last_error = engine->status().last_error.empty()
                       ? "runtime engine tick failed"
                       : engine->status().last_error;
      if (error != nullptr) {
        *error = last_error;
      }
      return false;
    }
    if (!overlay_error.empty()) {
      last_error = overlay_error;
      if (error != nullptr) {
        *error = last_error;
      }
      return false;
    }
    return true;
  }
};

}  // namespace

int main(int argc, char** argv) {
  const char* program =
      (argc > 0 && argv[0] != nullptr) ? argv[0] : "drunken_goddess";
  const LaunchOptions launch =
      parse_launch_options(collect_arguments(argc, argv));
  if (!launch.error.empty()) {
    std::cerr << "error: " << launch.error << "\n\n"
              << dg::core::usage_text(program);
    return 2;
  }
  const dg::core::CliParseResult parsed =
      dg::core::parse_cli(launch.remaining_args);
  if (!parsed.ok) {
    std::cerr << "error: " << parsed.error << "\n\n"
              << dg::core::usage_text(program);
    return 2;
  }

  const dg::core::CliOptions& options = parsed.options;
  switch (options.action) {
    case dg::core::CliAction::ShowHelp:
      std::cout << dg::core::usage_text(program);
      return 0;
    case dg::core::CliAction::ShowVersion:
      std::cout << dg::core::build_summary() << '\n';
      return 0;
    case dg::core::CliAction::SelfTest:
      return run_self_test_mode();
    case dg::core::CliAction::Run:
      break;
  }

  if (options.console_commands_check) {
    // Device gate 9 (p29): run the console command checks before any
    // logger/telemetry owner exists; the canonical marker goes to stdout and,
    // with --log-file PATH, to that capture file (logs/console_commands.log).
    return dg::ps4app::run_console_commands_check_cli(options.log_file);
  }

  auto logger = std::make_shared<dg::core::Logger>(options.log_level);
  const dg::core::LogSink stderr_sink = dg::core::make_stderr_sink();
  if (!options.log_file.empty()) {
    auto file = std::make_shared<std::ofstream>(options.log_file,
                                                std::ios::out | std::ios::app);
    if (!*file) {
      std::cerr << "error: cannot open log file: " << options.log_file << '\n';
      return 1;
    }
    const dg::core::LogSink stream_sink = dg::core::make_stream_sink(*file);
    logger->add_sink([file, stream_sink](const dg::core::LogRecord& record) {
      stream_sink(record);
    });
  } else {
    logger->add_sink(stderr_sink);
  }

  dg::core::AppTelemetry telemetry;
  dg::core::AppTelemetryOptions telemetry_options;
  telemetry_options.enabled = options.telemetry_enabled;
  telemetry_options.log_file_path = options.telemetry_file;
  telemetry_options.echo_sink = stderr_sink;
  std::string telemetry_error;
  if (!telemetry.initialize(telemetry_options, logger, &telemetry_error)) {
    std::cerr << "warning: telemetry disabled: " << telemetry_error << '\n';
  }
  dg::core::set_default_logger(logger);

  if (telemetry.enabled()) {
    if (!telemetry.log_file_open()) {
      dg::core::log_warn(
          "telemetry",
          "cannot open telemetry log file: " + telemetry.last_file_error());
    }
    telemetry.milestone(dg::core::StartupMilestone::ProcessStart);
  }

  dg::core::log_info("app", "drunken_goddess " + dg::core::version_string() +
                                " starting (PS4 runtime entry, platform=" +
                                dg::core::platform_name() + ")");
  if (options.simulate_fatal) {
    // Fatal-path fixture (p29, gate 8): trigger the real installed fatal
    // handler. Run with a dedicated --telemetry-file (for example
    // /temp0/p29/fatal_injection.log) so the FATAL record never contaminates
    // the normal session telemetry.log; the handler writes
    // "<UTC> [FATAL] crash: FATAL message=simulated fatal: --simulate-fatal"
    // and mirrors "[FATAL] ..." to stderr/Klog before aborting.
    dg::core::log_info("app", "simulating fatal error (--simulate-fatal)");
    telemetry.flush();
    dg::platform::fatalError(dg::ps4app::kSimulatedFatalMessage);
  }
  dg::core::log_debug("app", "debug logging enabled");
  if (!options.passthrough.empty()) {
    dg::core::log_info("app", "passthrough arguments: " +
                                  std::to_string(options.passthrough.size()));
  }

  // Memory telemetry (p29): report the real eboot image size for the
  // executable category; other categories stay zero until subsystems track
  // their own allocations (no invented figures are emitted).
  const std::uint64_t executable_bytes =
      dg::ps4app::measure_file_bytes(dg::platform::executablePath());
  if (telemetry.enabled() && executable_bytes > 0) {
    telemetry.set_memory_usage(dg::core::MemoryCategory::Executable,
                               executable_bytes);
  }

  // Crash/exception handler (fix02): the original shipping build installs SEH
  // exception handlers and parses -crashreports/-noexceptionhandler; the PS4
  // entry now installs a bounded crash report writer + terminate/fatal-signal
  // handlers after telemetry init so a crash produces a console-readable report
  // and a [FATAL] telemetry record instead of only Klog stderr.
  dg::ps4app::CrashHandler crash_handler;
  if (launch.no_crash_handler) {
    dg::core::log_info("crash", "crash handler disabled (--no-crash-handler)");
  } else {
    dg::ps4app::CrashHandlerOptions crash_options;
    crash_options.report_dir = launch.crash_report_dir;
    crash_options.telemetry = telemetry.telemetry();
    crash_options.version = dg::core::version_string();
    crash_options.log_file = options.log_file;
    // fix04: record the real telemetry file (the CLI option is normally empty
    // and AppTelemetry then uses default_telemetry_log_path()), so console
    // crash reports point at the file that actually holds the telemetry.
    std::string effective_telemetry_file = options.telemetry_file;
    if (effective_telemetry_file.empty()) {
      effective_telemetry_file = telemetry.log_file_path();
    }
    if (effective_telemetry_file.empty() && telemetry.enabled()) {
      effective_telemetry_file = dg::core::default_telemetry_log_path();
    }
    crash_options.telemetry_file = effective_telemetry_file;
    std::string crash_error;
    if (crash_handler.install(crash_options, &crash_error)) {
      crash_handler.setCheckpoint("process.start");
      const std::string crash_dir =
          launch.crash_report_dir.empty()
              ? std::string(dg::ps4app::kPs4CrashReportDirDefault)
              : launch.crash_report_dir;
      dg::core::log_info("crash", "crash handler installed report_dir=" +
                                      crash_dir + " fallback=" +
                                      dg::ps4app::kPs4CrashReportDirFallback +
                                      " exception_api=signal+terminate");
    } else {
      dg::core::log_warn("crash", "crash handler unavailable: " + crash_error);
    }
  }

  dg::ps4app::Ps4RuntimeConfig runtime_config;
  runtime_config.replay_path = launch.replay_path;
  runtime_config.save_root_override = launch.save_root;
  runtime_config.asset_root = launch.asset_root;
  const std::string engine_asset_root =
      runtime_config.asset_root.empty() ? std::string(kDefaultAssetRoot)
                                        : runtime_config.asset_root;
  const std::string movies_manifest =
      resolve_movies_manifest(launch, engine_asset_root);
  runtime_config.movies_manifest_path = movies_manifest;

  const std::string save_root_override = runtime_config.save_root_override;
  const std::uint32_t render_width = runtime_config.render_width;
  const std::uint32_t render_height = runtime_config.render_height;

  std::uint64_t telemetry_frames = 0;
  runtime_config.frame_observer = [&telemetry, &telemetry_frames](
                                      std::uint64_t, std::uint64_t nanos) {
    telemetry.record_frame(nanos);
    ++telemetry_frames;
    if (telemetry.enabled() && telemetry_frames % 300 == 0) {
      telemetry.log_frame_stats();
      telemetry.log_memory_snapshot();
    }
  };

  RuntimeEntryBridge bridge;
  runtime_config.exit_requested = [&bridge]() { return bridge.exit_requested; };
  runtime_config.overlay_callback =
      [&bridge](dg::render::Renderer& active_renderer,
                const dg::render::ps4::Ps4VideoPresentContext&,
                std::string* error) {
        return bridge.handlePortsOverlay(active_renderer, error);
      };

  dg::ps4app::RuntimeEngineConfig engine_config;
  engine_config.repo_root = launch.repo_root;
  engine_config.asset_root = engine_asset_root;
  engine_config.save_root = save_root_override;
  engine_config.movies_manifest_path = movies_manifest;
  // fix02 language flow: --language is optional. The engine no longer pins
  // system_language/language to --language; empty lets the recovered boot
  // LanguageSelect keep its default highlight and propagates the selected
  // language to the UI flow, while a passed --language selects that boot
  // language through the same LanguageSelect path.
  engine_config.language = "en";
  engine_config.system_language.clear();
  engine_config.select_language = launch.language;
  engine_config.viewport_width = render_width;
  engine_config.viewport_height = render_height;
  engine_config.write_boot_outputs = false;
  engine_config.replay_boot_flow = false;
  // Packaged PS4 runs require every recovered asset bundle, font atlas and
  // data input: a missing input stops startup with an explicit error instead
  // of running a reduced flow.
  engine_config.allow_missing_assets = false;
  engine_config.enable_persistence = runtime_config.enable_persistence;
  engine_config.enable_assets = runtime_config.enable_assets;
  engine_config.enable_audio = runtime_config.enable_audio;
  engine_config.enable_input = runtime_config.enable_input;
  engine_config.enable_video = runtime_config.enable_video;
  engine_config.enable_boot_slice = true;
  engine_config.enable_ui = true;
  engine_config.enable_story = true;
  engine_config.enable_gameplay = true;
  engine_config.enable_overlay_render = true;
  // The real UI render happens inside the ports' overlay_callback using the
  // active GNM renderer and D04RenderSink; the engine's overlay_callback seam
  // is used for that draw while the GNM frame is open.
  engine_config.overlay_callback = [&bridge](double,
                                            dg::ps4app::RuntimeFlowState) {
    bridge.drawEngineOverlay();
  };

  dg::ps4app::RuntimeEngine engine(std::move(engine_config));
  bridge.engine = &engine;
  engine.attachTelemetry(telemetry.telemetry());

  dg::ps4app::RuntimeFacade facade;
  facade.setMilestoneSink([&telemetry](dg::core::StartupMilestone milestone) {
    telemetry.milestone(milestone);
  });

  std::unique_ptr<dg::ps4app::Ps4RuntimePorts> ports;
  bool engine_ready = true;
  auto shutdown_engine_and_facade = [&]() {
    if (engine_ready) {
      engine.finishStateTelemetry();
      engine.shutdown();
      engine.attachTelemetry(nullptr);
      engine_ready = false;
    }
    bridge.input_state = nullptr;
    bridge.resetOverlay();
    if (ports) {
      facade.shutdown(*ports);
      ports.reset();
    }
  };

  // fix02 startup order: engine.initialize (mounts the shared asset registry
  // once) -> engine.start (recovered boot slice -> title) -> facade.start
  // (ports adopt the shared registry; emits PlatformReady/PackageReady/
  // TitleReady/InteractiveReady/StartupComplete). An INIT telemetry record
  // carries the observed order and verdict.
  dg::ps4app::StartupOrderRecorder startup_order;
  std::string runtime_error;
  const bool startup_ok = dg::ps4app::runStartupSequence(
      startup_order,
      [&](std::string* detail) {
        crash_handler.setCheckpoint("engine.initialize");
        return engine.initialize(detail);
      },
      [&](std::string* detail) {
        crash_handler.setCheckpoint("engine.start");
        return engine.start(detail);
      },
      [&](std::string* detail) {
        crash_handler.setCheckpoint("facade.start");
        // Adopt the engine's mounted registry so Ps4RuntimePorts does not
        // mount /app0/assets a second time.
        runtime_config.shared_assets = engine.assetRegistry();
        ports = std::make_unique<dg::ps4app::Ps4RuntimePorts>(
            std::move(runtime_config));
        bridge.input_state = &ports->inputState();
        return facade.start(*ports, detail);
      },
      telemetry.telemetry(), &runtime_error);
  if (!startup_ok) {
    const std::string init_prefix = "engine.initialize: ";
    const std::string start_prefix = "engine.start: ";
    if (runtime_error.rfind(init_prefix, 0) == 0) {
      dg::core::log_error("ps4_app",
                          "runtime engine initialize failed: " +
                              runtime_error.substr(init_prefix.size()));
    } else if (runtime_error.rfind(start_prefix, 0) == 0) {
      dg::core::log_error("ps4_app", "runtime engine start failed: " +
                                         runtime_error.substr(start_prefix.size()));
    }
    dg::core::log_error("ps4_app", "startup failed: " + runtime_error);
    shutdown_engine_and_facade();
    dg::core::log_info("app", "runtime shutdown complete");
    crash_handler.restore();
    telemetry.flush();
    telemetry.shutdown();
    return 1;
  }
  dg::core::log_info("startup", "order " + startup_order.telemetryMessage());

  // Gate 8 memory evidence: at least one MEMORY_TOTAL (+ non-zero MEMORY
  // category lines) snapshot per run, after the six startup milestones.
  telemetry.log_memory_snapshot();

  dg::core::log_info(
      "app", "runtime engine ready: ui_screens=" +
                 std::to_string(engine.status().ui_screen_count) +
                 " story_scripts=" +
                 std::to_string(engine.status().story_script_count) +
                 " audio_cues=" +
                 std::to_string(engine.status().audio_cue_count) +
                 " movies=" +
                 std::to_string(engine.status().video_movie_count) +
                 " language=" + engine.status().boot_language +
                 " ui_language=" + engine.status().ui_language +
                 " asset_packs=" +
                 std::to_string(engine.status().asset_pack_count) +
                 " asset_pack_bytes=" +
                 std::to_string(engine.status().asset_pack_bytes) +
                 " asset_mounts=" +
                 std::to_string(engine.status().asset_mount_count) +
                 " asset_shared=" +
                 (engine.status().asset_registry_shared ? "1" : "0"));
  if (ports) {
    const bool same_registry = ports->assetRegistry() != nullptr &&
                               ports->assetRegistry().get() ==
                                   engine.assetRegistry().get();
    dg::core::log_info(
        "assets",
        "ps4 ports registry_shared=" + std::string(same_registry ? "1" : "0") +
            " ports_mounts=" + std::to_string(ports->assetMountCount()) +
            " engine_mounts=" +
            std::to_string(engine.status().asset_mount_count));
  }

  crash_handler.setCheckpoint("frame-loop");
  const std::uint64_t frames_run = facade.pump(*ports, options.max_frames);

  bool run_failed = false;
  std::string run_error;
  if (!ports->fatalError().empty()) {
    run_error = "frame failure: " + ports->fatalError();
  } else if (!ports->lastFrameOk()) {
    run_error = ports->lastError().empty() ? "last frame failed"
                                           : "last frame failed: " +
                                                 ports->lastError();
  } else if (!ports->inputError().empty()) {
    run_error = "replay input error: " + ports->inputError();
  } else if (!bridge.last_error.empty()) {
    run_error = "runtime bridge error: " + bridge.last_error;
  } else if (!engine.status().last_error.empty()) {
    run_error = "runtime engine error: " + engine.status().last_error;
  }
  if (!run_error.empty()) {
    run_failed = true;
    dg::core::log_error("ps4_app", run_error);
  }

  if (!run_failed) {
    dg::core::log_info(
        "app", "runtime frame loop complete: frames=" +
                   std::to_string(frames_run) + " engine_frames=" +
                   std::to_string(engine.status().frames) + " states=" +
                   std::to_string(engine.stateTelemetry().coverage()) + "/" +
                   std::to_string(dg::ps4app::kRuntimeFlowStateCount) +
                   " current=" +
                   dg::ps4app::runtimeFlowStateName(engine.currentState()));
  }

  crash_handler.setCheckpoint("shutdown");
  shutdown_engine_and_facade();
  dg::core::log_info("app", "runtime shutdown complete");

  crash_handler.restore();
  telemetry.flush();
  telemetry.shutdown();
  return run_failed ? 1 : 0;
}
