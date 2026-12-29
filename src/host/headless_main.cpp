// dg_headless_loop - deterministic headless demo CLI for the d08 core loop.
#include <cstdio>
#include <cstdlib>
#include <string>

#include "core/headless_host.h"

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
        } else if (arg == "--verbose") {
            verbose = true;
        } else {
            std::fprintf(stderr, "error: unknown option %s\n", arg.c_str());
            print_usage();
            return 2;
        }
    }

    HeadlessHost host(options);
    const HeadlessResult result = host.run();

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

    return 0;
}
