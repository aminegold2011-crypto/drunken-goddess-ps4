#include "dg/replay/shell_adapter.hpp"

#include <utility>

#include "dg/replay/player.hpp"
#include "dg/replay/sha256.hpp"

namespace dg::replay {

ShellReplayAdapter::ShellReplayAdapter(std::string golden_manifest_path)
    : golden_manifest_path_(std::move(golden_manifest_path)) {}

ShellReplayAdapter::~ShellReplayAdapter() = default;

GoldenVerifySummary ShellReplayAdapter::verifyGolden(const std::string& entry_id) const {
    if (golden_manifest_path_.empty()) {
        GoldenVerifySummary summary;
        summary.ok = false;
        summary.error = "ShellReplayAdapter has no golden manifest path configured";
        return summary;
    }
    GoldenVerifyOptions options;
    options.only_id = entry_id;
    return verify_golden_corpus(golden_manifest_path_, options);
}

BootFlowRecordResult ShellReplayAdapter::recordBootFlowScenario(const std::string& scenario) {
    return record_boot_flow_scenario(scenario);
}

ShellReplayOutcome ShellReplayAdapter::replayOnMachine(const ReplayData& data,
                                                       core::StateMachine& machine,
                                                       InputBridge bridge) {
    ShellReplayOutcome outcome;
    outcome.expected_hash = data.header.expected_trace_hash;

    ReplayPlayer player(data, machine, std::move(bridge));
    if (!player.ok()) {
        outcome.error = player.error();
        return outcome;
    }

    const bool played = player.play();
    outcome.actual_hash = player.trace_hash();
    outcome.hash_matches = player.hash_matches();
    outcome.trace_text = player.trace().text();
    outcome.metrics.frames = player.frame_index();
    outcome.metrics.events = data.event_count();
    outcome.metrics.ticks = machine.stats().ticks;
    outcome.metrics.events_dispatched = machine.stats().events_dispatched;
    outcome.metrics.transitions = machine.stats().transitions_applied;
    outcome.metrics.renders = machine.stats().renders;
    outcome.metrics.quit = machine.quit_requested() ? 1 : 0;
    outcome.metrics.stack_empty = machine.empty() ? 1 : 0;

    if (!player.ok()) {
        outcome.error = player.error();
    } else if (!played || player.frame_index() != data.frames.size()) {
        outcome.error = "replay did not consume all frames";
    } else if (!outcome.hash_matches) {
        outcome.error = "trace hash mismatch: expected " + outcome.expected_hash +
                        ", got " + outcome.actual_hash;
    } else {
        outcome.ok = true;
    }
    return outcome;
}

std::string ShellReplayAdapter::hashOutput(const std::string& text) {
    return sha256_hex(text);
}

} // namespace dg::replay
