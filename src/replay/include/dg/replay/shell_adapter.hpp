// Thin integration adapter between the future host runtime shell (r11) and
// the r07/r24 replay/regression harness.
//
// The runtime shell owns platform initialization, windowing, renderer/audio/
// video backends, state-machine construction, input mapping and frame pacing.
// This adapter does not implement or replace any of that. It only exposes the
// replay hooks the shell needs:
//
//   * recordBootFlowScenario(): deterministic recording of the recovered
//     BootFlow state machine used by headless/scripted shell modes;
//   * replayOnMachine(): replay a ReplayData on a shell-prepared
//     core::StateMachine (the shell queues the exact initial state stack before
//     calling) and return trace hash/metrics for verification;
//   * verifyGolden(): run the committed golden corpus (or one entry id) without
//     creating a window or touching platform/audio/video services;
//   * hashOutput(): SHA-256 in the same canonical form as the corpus hashes,
//     for shell-produced traces/reports.
//
// The adapter links only against `dg_replay` (and transitively the modules
// already used by `dg_replay`); the standalone runner CLI is not required.
#pragma once

#include <string>

#include "core/state_machine.h"
#include "dg/replay/harness.hpp"
#include "dg/replay/recorder.hpp"
#include "dg/replay/regression.hpp"
#include "dg/replay/replay_types.hpp"

namespace dg::replay {

struct ShellReplayOutcome {
    bool ok = false;
    std::string error;
    std::string expected_hash;
    std::string actual_hash;
    bool hash_matches = false;
    std::string trace_text;
    ReplayGoldenMetrics metrics{};
};

class ShellReplayAdapter {
public:
    // `golden_manifest_path` may be empty when only record/replay helpers are
    // used; verifyGolden() then reports a clear error.
    explicit ShellReplayAdapter(std::string golden_manifest_path = {});
    ~ShellReplayAdapter();

    ShellReplayAdapter(const ShellReplayAdapter&) = delete;
    ShellReplayAdapter& operator=(const ShellReplayAdapter&) = delete;

    const std::string& goldenManifestPath() const noexcept {
        return golden_manifest_path_;
    }

    // Verifies all entries (or only `entry_id` when non-empty) of the corpus
    // referenced by goldenManifestPath(). Safe to call from a shell self-test
    // or headless CLI mode; no window/backend is created.
    GoldenVerifySummary verifyGolden(const std::string& entry_id = {}) const;

    // Records the built-in recovered BootFlow scenario (optionally overriding
    // the header scenario for a shell-specific name) exactly as dg_replay does.
    static BootFlowRecordResult recordBootFlowScenario(const std::string& scenario = {});

    // Replays `data` on the shell-prepared state machine. The machine must be
    // queued with the identical initial state stack used when recording; the
    // adapter attaches a TraceRecorder through ReplayPlayer and restores any
    // previous observer when it returns. `bridge` must match the recording.
    static ShellReplayOutcome replayOnMachine(
        const ReplayData& data, core::StateMachine& machine,
        InputBridge bridge = boot_flow_input_bridge);

    // SHA-256 (64 lowercase hex) of canonical output text, matching the hash
    // function used for golden traces/reports.
    static std::string hashOutput(const std::string& text);

private:
    std::string golden_manifest_path_;
};

} // namespace dg::replay
