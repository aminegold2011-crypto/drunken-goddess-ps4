#!/usr/bin/env python3
"""Patch the p95+a15+a23 source tree to input-driven runtime entry flow.

Applies the same input-driven router a48 used in runtime_entry_flow.{h,cpp}
(already copied) to the a23/p91 ps4_entry.cpp and exposes
Ps4RuntimePorts::inputState() so presented frames read the polled FrameState.
"""
from pathlib import Path
import sys

root = Path(sys.argv[1] if len(sys.argv) > 1 else r"C:\dgps4-a51\v21\final_src2")

def replace_once(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"{path}: expected 1 occurrence, found {n} for {old[:60]!r}")
    path.write_text(text.replace(old, new, 1), encoding="utf-8", newline="")

# ---------------- ps4_runtime_ports.h ----------------
h = root / "src/ps4_app/ps4_runtime_ports.h"
text = h.read_text(encoding="utf-8")
old = 'namespace dg::ps4app {\n'
new = 'namespace dg::input {\nstruct FrameState;\n}\n\nnamespace dg::ps4app {\n'
assert text.count(old) == 1
text = text.replace(old, new, 1)
old = '  // First fatal runtime error observed after startup (e.g. frame submission\n'
if text.count(old) != 1:
    raise SystemExit("ports.h insert marker not found")
new = ('  // Last polled input state (DualShock 4 or ReplayRuntimeInput); idle when\n'
       '  // input is disabled. Used by the entry flow router to map fresh action\n'
       '  // edges (Confirm/Cancel/Menu/TabRight) onto RuntimeEngine transitions.\n'
       '  const dg::input::FrameState& inputState() const noexcept;\n'
       '  // First fatal runtime error observed after startup (e.g. frame submission\n')
text = text.replace(old, new, 1)
h.write_text(text, encoding="utf-8", newline="")

# ---------------- ps4_runtime_ports.cpp ----------------
c = root / "src/ps4_app/ps4_runtime_ports.cpp"
text = c.read_text(encoding="utf-8")
old = '  std::unique_ptr<dg::input::RuntimeInput> input;\n  // Non-owning view of `input` when it is a ReplayRuntimeInput (replay_path).\n'
if text.count(old) != 1:
    raise SystemExit("ports.cpp input member marker not found")
new = ('  std::unique_ptr<dg::input::RuntimeInput> input;\n'
       '  // Idle action state returned by inputState() when input is disabled.\n'
       '  dg::input::FrameState idle_input_state;\n'
       '  // Non-owning view of `input` when it is a ReplayRuntimeInput (replay_path).\n')
text = text.replace(old, new, 1)
old = 'std::uint64_t Ps4RuntimePorts::framesStepped() const noexcept {\n  return impl_->frames_stepped;\n}\n'
if text.count(old) != 1:
    raise SystemExit("ports.cpp framesStepped marker not found")
new = old + ('\nconst dg::input::FrameState& Ps4RuntimePorts::inputState() const noexcept {\n'
             '  if (impl_->input) {\n'
             '    return impl_->input->state();\n'
             '  }\n'
             '  return impl_->idle_input_state;\n'
             '}\n')
text = text.replace(old, new, 1)
c.write_text(text, encoding="utf-8", newline="")

# ---------------- ps4_entry.cpp ----------------
e = root / "src/ps4_app/ps4_entry.cpp"
text = e.read_text(encoding="utf-8")
old = '#include "ps4_app/runtime_engine.h"\n#include "ps4_app/runtime_state_telemetry.h"\n'
if text.count(old) != 1:
    raise SystemExit("entry include marker not found")
new = ('#include "ps4_app/runtime_engine.h"\n'
       '#include "ps4_app/runtime_entry_flow.h"\n'
       '#include "ps4_app/runtime_state_telemetry.h"\n')
text = text.replace(old, new, 1)

start = text.index('// Drives the recovered RuntimeEngine flow one real transition per presented')
end = text.index('// Persistent D04RenderSink adapter for the active GNM renderer.')
driver = '''// Drives the recovered RuntimeEngine flow from fresh input edges (DualShock 4
// or ReplayRuntimeInput). Each presented frame reads the polled ports input
// state and dispatches at most one recovered transition; normal play never
// exits on its own, and Quit is only requested by an explicit Cancel/Menu edge
// (or the terminal SaveLoad screen returning to shutdown).
class RecoveredFlowDriver {
 public:
  explicit RecoveredFlowDriver(dg::ps4app::RuntimeEngine& engine)
      : engine_(engine) {}

  void advance(const dg::input::FrameState& input) {
    if (exit_requested_ || failed_) {
      return;
    }
    const dg::ps4app::RuntimeFlowState before = engine_.currentState();
    std::string error;
    if (!dg::ps4app::dispatchEntryFlowInput(engine_, input, &exit_requested_,
                                             &error)) {
      fail(error.empty() ? "recovered flow transition failed" : error);
      return;
    }
    const dg::ps4app::RuntimeFlowState after = engine_.currentState();
    if (after != before || exit_requested_) {
      dg::core::log_debug(
          "ps4_app",
          "flow input state=" +
              std::string(dg::ps4app::runtimeFlowStateName(after)) +
              (exit_requested_ ? " (quit requested)" : ""));
    }
  }

  void fail(const std::string& message) {
    if (failed_) {
      return;
    }
    failed_ = true;
    error_ = message;
    dg::core::log_error("ps4_app", "runtime flow failed: " + error_);
  }

  bool exitRequested() const noexcept { return exit_requested_; }
  bool failed() const noexcept { return failed_; }
  const std::string& error() const noexcept { return error_; }

 private:
  dg::ps4app::RuntimeEngine& engine_;
  bool exit_requested_ = false;
  bool failed_ = false;
  std::string error_;
};

'''
text = text[:start] + driver + text[end:]

old = '''  RecoveredFlowDriver flow(engine);
  OverlayRendererState overlay_state;

  std::uint64_t telemetry_frames = 0;
  runtime_config.frame_step = [&engine, &flow](std::uint64_t, double delta) {
'''
if text.count(old) != 1:
    raise SystemExit("entry driver/flow marker not found")
new = '''  RecoveredFlowDriver flow(engine);
  OverlayRendererState overlay_state;
  const dg::input::FrameState* input_state = nullptr;

  std::uint64_t telemetry_frames = 0;
  runtime_config.frame_step = [&engine, &flow](std::uint64_t, double delta) {
'''
text = text.replace(old, new, 1)

old = '''  runtime_config.exit_requested = [&flow]() {
    return flow.complete() || flow.failed();
  };
  runtime_config.frame_observer = [&telemetry, &telemetry_frames, &flow](
                                      std::uint64_t, std::uint64_t nanos) {
    telemetry.record_frame(nanos);
    ++telemetry_frames;
    if (telemetry.enabled() && telemetry_frames % 300 == 0) {
      telemetry.log_frame_stats();
      telemetry.log_memory_snapshot();
    }
    // Advance the recovered flow after this frame is presented so every
    // entered screen (title -> menu -> bar -> search -> result -> pause ->
    // settings -> save_load) is drawn at least once environment.
    flow.advance();
  };

  dg::ps4app::Ps4RuntimePorts ports(std::move(runtime_config));
'''
if old not in text:
    # fall back to the actual text (comment line may differ)
    import re
    m = re.search(r"  runtime_config\.exit_requested = \[&flow\]\(\) \{\n    return flow\.complete\(\) \|\| flow\.failed\(\);\n  \};\n  runtime_config\.frame_observer = .*?\n  \};\n\n  dg::ps4app::Ps4RuntimePorts ports\(std::move\(runtime_config\)\);\n", text, re.S)
    if not m:
        raise SystemExit("entry exit_requested/frame_observer block not found")
    old = m.group(0)
new = '''  runtime_config.exit_requested = [&flow]() {
    return flow.failed() || flow.exitRequested();
  };
  runtime_config.frame_observer = [&telemetry, &telemetry_frames, &flow,
                                   &input_state](std::uint64_t,
                                                 std::uint64_t nanos) {
    telemetry.record_frame(nanos);
    ++telemetry_frames;
    if (telemetry.enabled() && telemetry_frames % 300 == 0) {
      telemetry.log_frame_stats();
      telemetry.log_memory_snapshot();
    }
    // Route fresh input edges after the frame is presented: each recovered
    // screen is drawn at least once and a transition happens only on a fresh
    // Confirm/Cancel/Menu/TabRight action from the polled input state.
    if (input_state != nullptr) {
      flow.advance(*input_state);
    }
  };

  dg::ps4app::Ps4RuntimePorts ports(std::move(runtime_config));
  input_state = &ports.inputState();
'''
text = text.replace(old, new, 1)

old = '''  if (flow.complete()) {
    dg::core::log_info(
        "ps4_app",
        "recovered flow complete: frames=" + std::to_string(frames_run) +
            " states=" +
            std::to_string(engine.stateTelemetry().coverage()) + "/" +
            std::to_string(dg::ps4app::kRuntimeFlowStateCount) +
            " current=" +
            dg::ps4app::runtimeFlowStateName(engine.currentState()));
  } else if (!run_failed) {
    dg::core::log_warn(
        "ps4_app",
        "frame loop stopped before flow completion: frames=" +
            std::to_string(frames_run) + " states=" +
            std::to_string(engine.stateTelemetry().coverage()) + "/" +
            std::to_string(dg::ps4app::kRuntimeFlowStateCount) + " current=" +
            dg::ps4app::runtimeFlowStateName(engine.currentState()));
  }
'''
if text.count(old) != 1:
    raise SystemExit("entry end-log block not found")
new = '''  if (flow.exitRequested() && !run_failed) {
    dg::core::log_info(
        "ps4_app",
        "recovered flow quit requested: frames=" + std::to_string(frames_run) +
            " states=" +
            std::to_string(engine.stateTelemetry().coverage()) + "/" +
            std::to_string(dg::ps4app::kRuntimeFlowStateCount) +
            " current=" +
            dg::ps4app::runtimeFlowStateName(engine.currentState()));
  } else if (!run_failed) {
    dg::core::log_info(
        "ps4_app",
        "runtime frame loop complete: frames=" + std::to_string(frames_run) +
            " states=" +
            std::to_string(engine.stateTelemetry().coverage()) + "/" +
            std::to_string(dg::ps4app::kRuntimeFlowStateCount) + " current=" +
            dg::ps4app::runtimeFlowStateName(engine.currentState()));
  }
'''
text = text.replace(old, new, 1)
e.write_text(text, encoding="utf-8", newline="")
print("patched ok")
