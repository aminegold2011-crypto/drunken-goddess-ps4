// PS4 application entry point for Drunken Goddess Reflux (p91/p92).
//
// Replaces src/main.cpp on DG_TARGET_PS4 builds. The entry point starts the
// concrete PS4 ports through the RuntimeFacade, then attaches and drives the
// real RuntimeEngine (p28): recovered boot slice, UI flow + real-asset
// overlay, EventScript/story runtime, gameplay/search runtime, persistence,
// assets, audio, input and video. Every presented GNM frame advances the
// engine once and draws the active recovered UI screen through D04RenderSink
// and RuntimeEngine::renderOverlay inside the presenter's overlay callback.
#include "ps4_app/runtime_engine.h"

#if !defined(DG_TARGET_PS4) || !DG_TARGET_PS4
#error "ps4_entry.cpp is compiled only for DG_TARGET_PS4 builds"
#endif

#include <cmath>
#include <cstdint>
#include <fstream>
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
#include "platform/timer.h"
#include "ps4_app/ps4_runtime_ports.h"
#include "ps4_app/runtime_entry_flow.h"
#include "ps4_app/runtime_facade.h"
#include "render/renderer.h"
#include "ui/d04_render_sink.h"

namespace {

constexpr const char* kApp0Root = "/app0";
constexpr const char* kApp0AssetRoot = "/app0/assets";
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

// Bridges the PS4 ports presenter callback, the real RuntimeEngine and the
// GNM D04RenderSink over a single frame lifecycle:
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
        last_error = flow_error.empty() ? "runtime entry flow failed" : flow_error;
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
  const dg::core::CliParseResult parsed =
      dg::core::parse_cli(collect_arguments(argc, argv));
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
  dg::core::log_debug("app", "debug logging enabled");
  if (!options.passthrough.empty()) {
    dg::core::log_info("app", "passthrough arguments: " +
                                  std::to_string(options.passthrough.size()));
  }

  std::uint64_t telemetry_frames = 0;
  dg::ps4app::Ps4RuntimeConfig runtime_config;
  // Runtime pass-through options (task p27): --replay PATH feeds input from a
  // recorded .dgrp/JSON replay; --save-root PATH overrides /data/DrunkenGoddessReflux.
  for (std::size_t i = 0; i < options.passthrough.size(); ++i) {
    const std::string& arg = options.passthrough[i];
    auto consume = [&](const char* name, std::string& out) -> int {
      const std::string flag(name);
      if (arg == flag) {
        if (i + 1 >= options.passthrough.size()) return -1;
        out = options.passthrough[++i];
        return out.empty() ? -1 : 1;
      }
      const std::string prefix = flag + "=";
      if (arg.rfind(prefix, 0) == 0) {
        out = arg.substr(prefix.size());
        return out.empty() ? -1 : 1;
      }
      return 0;
    };
    int matched = consume("--replay", runtime_config.replay_path);
    if (matched < 0) {
      std::cerr << "error: missing value for --replay\n";
      return 2;
    }
    if (matched == 0) {
      matched = consume("--save-root", runtime_config.save_root_override);
      if (matched < 0) {
        std::cerr << "error: missing value for --save-root\n";
        return 2;
      }
    }
  }
  const std::string save_root_override = runtime_config.save_root_override;
  const std::uint32_t render_width = runtime_config.render_width;
  const std::uint32_t render_height = runtime_config.render_height;

  runtime_config.frame_observer = [&telemetry, &telemetry_frames](
                                      std::uint64_t, std::uint64_t nanos) {
    telemetry.record_frame(nanos);
    ++telemetry_frames;
    if (telemetry.enabled() && telemetry_frames % 300 == 0) {
      telemetry.log_frame_stats();
    }
  };

  RuntimeEntryBridge bridge;
  runtime_config.exit_requested = [&bridge]() { return bridge.exit_requested; };
  runtime_config.overlay_callback =
      [&bridge](dg::render::Renderer& active_renderer,
                const dg::render::ps4::Ps4VideoPresentContext&, std::string* error) {
        return bridge.handlePortsOverlay(active_renderer, error);
      };

  dg::ps4app::Ps4RuntimePorts ports(std::move(runtime_config));
  bridge.input_state = &ports.inputState();

  dg::ps4app::RuntimeEngineConfig engine_config;
  engine_config.repo_root = kApp0Root;
  engine_config.save_root = save_root_override;
  engine_config.asset_root = kApp0AssetRoot;
  engine_config.viewport_width = render_width;
  engine_config.viewport_height = render_height;
  engine_config.allow_missing_assets = false;
  engine_config.telemetry = telemetry.telemetry();
  engine_config.overlay_callback = [&bridge](double, dg::ps4app::RuntimeFlowState) {
    bridge.drawEngineOverlay();
  };

  dg::ps4app::RuntimeEngine engine(std::move(engine_config));
  bridge.engine = &engine;
  engine.attachTelemetry(telemetry.telemetry());

  dg::ps4app::RuntimeFacade facade;
  facade.setMilestoneSink([&telemetry](dg::core::StartupMilestone milestone) {
    telemetry.milestone(milestone);
  });

  bool runtime_ok = true;
  std::string runtime_error;
  if (!facade.start(ports, &runtime_error)) {
    runtime_ok = false;
    dg::core::log_error("ps4_app", "startup failed: " + runtime_error);
  } else if (!engine.initialize(&runtime_error)) {
    runtime_ok = false;
    dg::core::log_error("ps4_app",
                        "runtime engine initialize failed: " + runtime_error);
  } else if (!engine.start(&runtime_error)) {
    runtime_ok = false;
    dg::core::log_error("ps4_app",
                        "runtime engine start failed: " + runtime_error);
  } else {
    dg::core::log_info(
        "app", "runtime engine ready: ui_screens=" +
                   std::to_string(engine.status().ui_screen_count) +
                   " story_scripts=" +
                   std::to_string(engine.status().story_script_count) +
                   " audio_cues=" +
                   std::to_string(engine.status().audio_cue_count) +
                   " movies=" +
                   std::to_string(engine.status().video_movie_count));
    const std::uint64_t frames = facade.pump(ports);
    engine.finishStateTelemetry();
    if (!ports.fatalError().empty()) {
      runtime_ok = false;
      runtime_error = "frame failure: " + ports.fatalError();
    } else if (!ports.lastFrameOk()) {
      runtime_ok = false;
      runtime_error = ports.lastError().empty() ? "last frame failed"
                                                : "last frame failed: " +
                                                      ports.lastError();
    } else if (!ports.inputError().empty()) {
      runtime_ok = false;
      runtime_error = "replay input error: " + ports.inputError();
    } else if (!bridge.last_error.empty()) {
      runtime_ok = false;
      runtime_error = "runtime bridge error: " + bridge.last_error;
    } else if (!engine.status().last_error.empty()) {
      runtime_ok = false;
      runtime_error = "runtime engine error: " + engine.status().last_error;
    }
    if (!runtime_ok) {
      dg::core::log_error("ps4_app", runtime_error);
    } else {
      dg::core::log_info("app", "runtime frame loop complete: frames=" +
                                    std::to_string(frames) +
                                    " engine_frames=" +
                                    std::to_string(engine.status().frames));
    }
  }

  // Finish state telemetry while AppTelemetry is still bound, release the
  // D04RenderSink before the ports tear down the renderer, then shut down the
  // engine/ports and detach the telemetry pointer before telemetry.shutdown().
  if (engine.initialized()) {
    engine.finishStateTelemetry();
  }
  bridge.resetOverlay();
  engine.shutdown();
  engine.attachTelemetry(nullptr);
  facade.shutdown(ports);

  if (runtime_ok) {
    dg::core::log_info("app", "runtime shutdown complete");
  }
  telemetry.flush();
  telemetry.shutdown();
  return runtime_ok ? 0 : 1;
}
