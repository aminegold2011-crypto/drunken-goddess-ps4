// ScriptVm runtime integration adapter (task r14, clean-room).
//
// Wires the r02 ScriptVm to the r14 condition evaluator and event router
// without modifying src/runtime (the r11 runtime shell consumes this adapter
// when it is ready). The adapter installs:
//   * ConditionContext::evaluator -> ConditionEvaluator::callback()
//   * ScriptVm::EventSink        -> EventRouter::dispatch()
// and offers a deterministic wait driver (scripted auto-advance / choice /
// external event / timer stepping) used by tests and the future runtime loop.
#pragma once

#include <cstdint>
#include <string>
#include <string_view>
#include <vector>

#include "dg/event_runtime/condition_providers.hpp"
#include "dg/event_runtime/event_router.hpp"
#include "dg/story/vm.hpp"

namespace dg::event_runtime {

struct ScriptRunPolicy {
  // Timer advance per WaitingTimer step (seconds). <= 0 falls back to 1.0.
  double step_seconds = 0.1;
  int max_steps = 200000;
  bool auto_advance = true;
  int default_choice = 1;
  int max_choices_per_script = 64;
  bool auto_resume_external = true;
  // Optional explicit tags consumed by WaitingExternal before falling back to
  // auto_resume_external; a tag is delivered only when waiting_tag is empty or
  // equal to the tag.
  std::vector<std::string> external_tags;
};

struct ScriptRunReport {
  story::VmStatus final_status = story::VmStatus::Idle;
  int scripts = 0;
  int finished = 0;
  int steps = 0;
  int advances = 0;
  int choices = 0;
  int timer_steps = 0;
  int externals = 0;
  int events_emitted = 0;
  int events_routed = 0;
  int commands_executed = 0;
  bool faulted = false;
  std::string last_error;
};

// Drives a started ScriptVm until Finished/Fault or a wait the policy refuses
// to auto-resolve. Does not install conditions or an event sink.
ScriptRunReport drive_vm_to_completion(story::ScriptVm& vm,
                                       const ScriptRunPolicy& policy = {});

class RuntimeAdapter {
 public:
  RuntimeAdapter(story::ScriptVm& vm, RuntimeState& state,
                 ConditionEvaluator& conditions, EventRouter& router);
  ~RuntimeAdapter();

  RuntimeAdapter(const RuntimeAdapter&) = delete;
  RuntimeAdapter& operator=(const RuntimeAdapter&) = delete;

  // Installs the condition evaluator callback and the router event sink on
  // the VM. Calling attach() while attached is a no-op.
  void attach();
  void detach();
  bool attached() const { return attached_; }

  // Starts `script_path`, drives it with `policy` and returns per-script
  // counters. Attaches automatically when needed.
  ScriptRunReport run_script(std::string_view script_path,
                             const ScriptRunPolicy& policy = {});

  // Runs every script in `library` in library order, aggregating counters.
  // Script paths whose final status is not Finished are appended to
  // `non_finished` when provided.
  ScriptRunReport run_library(const story::ScriptLibrary& library,
                              const ScriptRunPolicy& policy = {},
                              std::vector<std::string>* non_finished = nullptr);

  int events_seen() const { return events_seen_; }
  RuntimeState& state() { return state_; }
  story::ScriptVm& vm() { return vm_; }

 private:
  story::ScriptVm& vm_;
  RuntimeState& state_;
  ConditionEvaluator& conditions_;
  EventRouter& router_;
  bool attached_ = false;
  int events_seen_ = 0;
};

}  // namespace dg::event_runtime
