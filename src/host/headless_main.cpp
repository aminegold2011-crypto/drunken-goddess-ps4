// dg_headless_loop - deterministic headless demo CLI for the d08 core loop,
// wired with the s13 app telemetry hook (boot/title/interactive milestones,
// frame timing stats and platform fatal-handler integration).
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <memory>
#include <string>
#include <vector>

#include "core/app_telemetry.h"
#include "core/headless_host.h"
#include "core/log.h"
#include "core/telemetry.h"
#include "platform/platform.h"

using namespace dg::core;

namespace {

void print_usage() {
    std::printf(
        "usage: dg_headless_loop [options]\n"
        "  --ticks N           tick budget (default 120)\n"
        "  --fixed-dt SECONDS  tick delta (default 0.0166667 = 1/60)\n"
        "  --boot-duration S   placeholder Boot duration in seconds (default 0.25)\n"
        "  --variable          use variable-step mode (one tick per scripted tick)\n"
        "  --no-script         do not use the default scripted input timeline\n"
        "  --telemetry-file P  append telemetry records to P (default <cacheDir>/logs/telemetry.log)\n"
        "  --no-telemetry      disable telemetry log/echo/fatal handler\n"
        "  --simulate-fatal    test hook: trigger platform fatalError after the run\n"
        "  --verbose           print the placeholder lifecycle trace\n"
        "  --help              show this help\n");
}

std::string format_stack(const std::vector<std::string>& stack) {
    std::string out = "[";
    for (std::size_t i = 0; i < stack.size(); ++i) {
        if (i != 0) {
            out += ", ";
        }
        out += stack[i];
    }
    out += "]";
    return out;
}

unsigned long long ull(std::uint64_t value) { return static_cast<unsigned long long>(value); }

} // namespace

int main(int argc, char** argv) {
    HeadlessOptions options;
    bool verbose = false;
    bool telemetry_enabled = true;
    bool saw_no_telemetry = false;
    bool saw_telemetry_file = false;
    bool simulate_fatal = false;
    std::string telemetry_file;

    for (int i = 1; i < argc; ++i) {
        const std::string arg = argv[i];
        auto next_value = [&](const char* name) -> const char* {
            if (i + 1 >= argc) {
                std::fprintf(stderr, "error: missing value for %s\n", name);
                std::exit(2);
            }
            return argv[++i];
        };

        if (arg == "--help" || arg == "-h") {
            print_usage();
            return 0;
        } else if (arg == "--ticks") {
            options.ticks = std::strtoull(next_value("--ticks"), nullptr, 10);
        } else if (arg == "--fixed-dt") {
            options.fixed_dt = std::strtod(next_value("--fixed-dt"), nullptr);
        } else if (arg == "--boot-duration") {
            options.placeholder.boot_duration_seconds =
                std::strtod(next_value("--boot-duration"), nullptr);
        } else if (arg == "--variable") {
            options.mode = StepMode::Variable;
        } else if (arg == "--no-script") {
            options.use_default_script = false;
            options.scripted_events.clear();
        } else if (arg == "--telemetry-file") {
            telemetry_file = next_value("--telemetry-file");
            if (telemetry_file.empty()) {
                std::fprintf(stderr, "error: missing value for --telemetry-file\n");
                return 2;
            }
            saw_telemetry_file = true;
        } else if (arg.rfind("--telemetry-file=", 0) == 0) {
            telemetry_file = arg.substr(std::string("--telemetry-file=").size());
            if (telemetry_file.empty()) {
                std::fprintf(stderr, "error: missing value for --telemetry-file\n");
                return 2;
            }
            saw_telemetry_file = true;
        } else if (arg == "--no-telemetry") {
            telemetry_enabled = false;
            saw_no_telemetry = true;
        } else if (arg == "--simulate-fatal") {
            simulate_fatal = true;
        } else if (arg == "--verbose") {
            verbose = true;
        } else {
            std::fprintf(stderr, "error: unknown option %s\n", arg.c_str());
            print_usage();
            return 2;
        }
    }

    if (saw_no_telemetry && saw_telemetry_file) {
        std::fprintf(stderr, "error: conflicting telemetry options: --no-telemetry and --telemetry-file\n");
        return 2;
    }

    auto logger = std::make_shared<Logger>(verbose ? LogLevel::Debug : LogLevel::Info);
    const LogSink stderr_sink = make_stderr_sink();
    logger->add_sink(stderr_sink);

    AppTelemetry telemetry;
    AppTelemetryOptions telemetry_options;
    telemetry_options.enabled = telemetry_enabled;
    telemetry_options.log_file_path = telemetry_file;
    telemetry_options.echo_sink = stderr_sink;
    std::string telemetry_error;
    if (!telemetry.initialize(telemetry_options, logger, &telemetry_error)) {
        std::fprintf(stderr, "warning: telemetry disabled: %s\n", telemetry_error.c_str());
    }
    set_default_logger(logger);

    if (telemetry.enabled()) {
        if (!telemetry.log_file_open()) {
            log_warn("telemetry", "cannot open telemetry log file: " + telemetry.last_file_error());
        }
        telemetry.milestone(StartupMilestone::ProcessStart);
    }

    std::string platform_error;
    if (!dg::platform::initialize(&platform_error)) {
        log_warn("platform", "platform initialize failed: " + platform_error);
    } else {
        telemetry.milestone(StartupMilestone::PlatformReady);
    }

    // Map placeholder boot/title/gameplay transitions to the canonical
    // startup milestones; frame callbacks feed simulated tick durations into
    // the s07 frame timing stats.
    bool interactive_reached = false;
    options.observer.on_lifecycle = [&telemetry, &interactive_reached](HeadlessLifecycleEvent event) {
        switch (event) {
            case HeadlessLifecycleEvent::BootEntered:
                telemetry.milestone(StartupMilestone::PackageReady);
                break;
            case HeadlessLifecycleEvent::TitleEntered:
                telemetry.milestone(StartupMilestone::TitleReady);
                break;
            case HeadlessLifecycleEvent::GameplayEntered:
                if (!interactive_reached) {
                    interactive_reached = true;
                    telemetry.milestone(StartupMilestone::InteractiveReady);
                    telemetry.milestone(StartupMilestone::StartupComplete);
                }
                break;
        }
    };
    options.observer.on_frame = [&telemetry](double tick_dt_seconds) {
        if (telemetry.enabled() && tick_dt_seconds > 0.0) {
            const double nanos = tick_dt_seconds * 1.0e9;
            telemetry.record_frame(static_cast<std::uint64_t>(nanos + 0.5));
        }
    };

    log_info("headless", "deterministic loop starting ticks=" + std::to_string(options.ticks) +
                             " mode=" +
                             (options.mode == StepMode::Variable ? "variable" : "fixed"));

    HeadlessHost host(options);
    const HeadlessResult result = host.run();

    if (telemetry.enabled()) {
        telemetry.log_frame_stats();
    }

    std::printf("[d08] headless loop mode=%s dt=%.6f ticks_budget=%llu\n",
                options.mode == StepMode::Variable ? "variable" : "fixed", options.fixed_dt,
                ull(result.tick_budget));

    if (verbose) {
        for (const auto& entry : result.trace) {
            std::printf("[d08] trace tick=%llu %-6s %s\n", ull(entry.tick), entry.action.c_str(),
                        entry.state.c_str());
        }
    }

    std::printf(
        "[d08] result ticks_run=%llu simulated_time=%.6f final_stack=%s quit=%d stack_empty=%d "
        "stopped_early=%d events_dispatched=%llu transitions_applied=%llu score=%.2f "
        "gameplay_ticks=%llu renders=%llu\n",
        ull(result.ticks_run), result.simulated_time, format_stack(result.final_stack).c_str(),
        result.quit_requested ? 1 : 0, result.stack_empty ? 1 : 0, result.stopped_early ? 1 : 0,
        ull(result.events_dispatched), ull(result.machine_stats.transitions_applied),
        result.placeholder_score, ull(result.gameplay_ticks), ull(result.machine_stats.renders));

    log_info("headless", "run complete ticks_run=" + std::to_string(result.ticks_run));
    telemetry.flush();

    if (simulate_fatal) {
        std::fflush(stdout);
        dg::platform::fatalError("simulated fatal: headless telemetry fatal handler test");
    }

    dg::platform::shutdown();
    telemetry.shutdown();
    return 0;
}
